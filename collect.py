"""Download what measure.py needs: the tasks, and for every test run the model's patch and what it saw on the way.

    python collect.py tasks swebench.json
    python collect.py epoch swebench.json sessions [log address ...]
    python collect.py openhands swebench.json sessions [archive address ...]

Without addresses, the last two go through every run in data/runs.csv. Epoch's logs can be 15 GB each, so only the
parts we need are read, with range requests. The OpenHands archives are read as a stream and never touch the disk.

    pip install zstandard
"""
import csv
import gzip
import http.client
import io
import json
import re
import struct
import sys
import tarfile
import threading
import time
import urllib.parse
import urllib.request
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import zstandard

from measure import added, comments, letters

DATA = Path(__file__).with_name("data")
AGENT = {"User-Agent": "python"}


def tasks(out):
    """The 500 tasks of SWE-bench Verified from Hugging Face."""
    rows = []
    while len(rows) < 500:
        query = urllib.parse.urlencode({"dataset": "princeton-nlp/SWE-bench_Verified", "config": "default",
                                        "split": "test", "offset": len(rows), "length": 50})
        request = urllib.request.Request("https://datasets-server.huggingface.co/rows?" + query, headers=AGENT)
        page = json.load(urllib.request.urlopen(request, timeout=60))["rows"]
        assert page and not any(r["truncated_cells"] for r in page)
        rows += [{k: r["row"][k] for k in ("instance_id", "repo", "patch", "problem_statement", "created_at")} for r in page]
    Path(out).write_text(json.dumps(rows), encoding="utf-8")
    print(len(rows), "tasks")


def worth_keeping(patch, task):
    """Measuring needs the session only if the patch has one of the human comments. Leaving out the rest saves gigabytes."""
    text = added(patch)
    return any(f" {letters(' '.join(lines))} " in text for _, lines in comments(task["patch"]))


# ---------------------------------------------------------------- Epoch AI

class Remote(io.RawIOBase):
    """A file on a web server, read piece by piece. One open connection per thread."""

    def __init__(self, address):
        parts = urllib.parse.urlsplit(address)
        self.host, self.path = parts.netloc, urllib.parse.quote(parts.path, safe="/%")
        self.local, self.at = threading.local(), 0
        head = urllib.request.Request(address, method="HEAD", headers=AGENT)
        self.size = int(urllib.request.urlopen(head, timeout=60).headers["Content-Length"])

    def piece(self, start, length):
        end = min(start + length, self.size) - 1
        for attempt in range(4):
            try:
                if getattr(self.local, "connection", None) is None:
                    self.local.connection = http.client.HTTPSConnection(self.host, timeout=60)
                self.local.connection.request("GET", self.path, headers={"Range": f"bytes={start}-{end}", **AGENT})
                answer = self.local.connection.getresponse()
                data = answer.read()
                if answer.status != 206:
                    raise OSError(f"HTTP {answer.status}")
                return data
            except (OSError, http.client.HTTPException):
                self.local.connection = None
                if attempt == 3:
                    raise
                time.sleep(1 + attempt)

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, offset, whence=0):
        self.at = offset + (0, self.at, self.size)[whence]
        return self.at

    def readinto(self, buffer):
        if self.at >= self.size:
            return 0
        data = self.piece(self.at, len(buffer))
        buffer[:len(data)] = data
        self.at += len(data)
        return len(data)


def beginning(remote, member):
    """One task's record up to its "store" field: messages and score. The event log after that is huge and repeats them."""
    header = remote.piece(member.header_offset, 30)
    start = member.header_offset + 30 + sum(struct.unpack("<HH", header[26:30]))
    unpack = zlib.decompressobj(-15) if member.compress_type == 8 else zstandard.ZstdDecompressor().decompressobj()
    text, done, step = bytearray(), 0, 1 << 17
    while done < member.compress_size:
        data = remote.piece(start + done, min(step, member.compress_size - done))
        text += unpack.decompress(data)
        done += len(data)
        step = min(step * 2, 1 << 20)
        patch = text.find(b'"model_patch"')
        store = text.find(b'"store"', patch) if patch >= 0 else -1
        if store >= 0:
            return text[:store].decode("utf-8", "ignore")
    return text.decode("utf-8", "ignore")


def epoch_session(text, task):
    def value(name, start=0):
        return json.JSONDecoder().raw_decode(text, re.compile(rf'"{name}"\s*:\s*').search(text, start).end())[0]

    scored = text.rfind('"swe_bench_scorer"')
    if scored < 0:
        return None   # the run has no result for this task
    score = value("swe_bench_scorer", scored)
    patch = (score.get("metadata") or {}).get("model_patch") or ""
    session = {"patch": patch, "passed": score["value"] in ("C", 1, True), "messages": []}
    if worth_keeping(patch, task):
        for m in value("messages"):
            parts = m["content"] if isinstance(m["content"], list) else [{"text": m["content"]}]
            session["messages"].append({
                "role": m["role"],
                "text": "\n".join(p.get("text") or p.get("reasoning") or "" for p in parts),
                "calls": [{"tool": c["function"], "args": c["arguments"]} for c in m.get("tool_calls") or []]})
    return session


def epoch(run, wanted):
    remote = Remote(run["log"])
    name = lambda member: re.sub(r"_epoch_\d+\.json$", "", member.filename[8:])
    members = zipfile.ZipFile(io.BufferedReader(remote, 1 << 18)).infolist()
    members = [m for m in members if m.filename.startswith("samples/") and name(m) in wanted]
    with ThreadPoolExecutor(3) as pool:
        found = pool.map(lambda m: epoch_session(beginning(remote, m), wanted[name(m)]), members)
        return {name(m): s for m, s in zip(members, found) if s}


# ---------------------------------------------------------------- OpenHands Index

def all_text(value):
    if isinstance(value, str):
        return value
    inside = value.values() if isinstance(value, dict) else value if isinstance(value, list) else ()
    return "\n".join(filter(None, map(all_text, inside)))


def openhands_messages(events):
    """The model's actions are its calls. Every other event counts as shown to it, down to the last string."""
    messages = []
    for event in events:
        by_model = event.get("source") == "agent"
        if event.get("kind") == "ActionEvent" or by_model and event.get("action"):
            args = {k: v for k, v in (event.get("action") or {}).items() if k != "kind"}
            args = args or (event.get("tool_call") or {}).get("arguments") or ""
            messages.append({"role": "assistant", "text": "", "calls": [{"tool": event.get("tool_name"), "args": args}]})
        elif event.get("kind") == "MessageEvent" and by_model:
            messages.append({"role": "assistant", "text": "", "calls": []})
        else:
            text = all_text({k: v for k, v in event.items() if k not in ("id", "timestamp")})
            messages.append({"role": "tool" if event.get("source") == "environment" else "user", "text": text, "calls": []})
    return messages


def openhands(run, wanted):
    sessions, solved = {}, None
    stream = urllib.request.urlopen(urllib.request.Request(run["log"], headers=AGENT), timeout=120)
    with tarfile.open(fileobj=stream, mode="r|gz") as archive:
        for member in archive:
            name = member.name.rsplit("/", 1)[-1]
            if name in ("output.report.json", "report.json") and member.size < 5e6:
                report = json.load(archive.extractfile(member))
                if "resolved_ids" in report:   # the January runs keep this list in a plain report.json
                    solved = set(report["resolved_ids"])
            elif name == "output.jsonl":
                for line in archive.extractfile(member):
                    task = re.search(rb'"instance_id":\s*"([^"]+)"', line)
                    if not task or task[1].decode() not in wanted:
                        continue
                    row = json.loads(line)
                    patch = (row.get("test_result") or {}).get("git_patch") or ""
                    keep = worth_keeping(patch, wanted[row["instance_id"]])
                    sessions[row["instance_id"]] = {
                        "patch": patch, "messages": openhands_messages(row.get("history") or []) if keep else []}
            if sessions and solved is not None:
                break
    for name, session in sessions.items():
        session["passed"] = name in (solved or ())
    return sessions


def main():
    if sys.argv[1] == "tasks":
        return tasks(sys.argv[2])
    chosen = (DATA / "tasks.txt").read_text().split()
    every = {t["instance_id"]: t for t in json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))}
    wanted = {name: every[name] for name in chosen}
    folder = Path(sys.argv[3])
    folder.mkdir(parents=True, exist_ok=True)
    read, team = {"epoch": (epoch, "Epoch AI"), "openhands": (openhands, "OpenHands Index")}[sys.argv[1]]
    for run in csv.DictReader(open(DATA / "runs.csv", encoding="utf-8")):
        if run["run_by"] != team or len(sys.argv) > 4 and run["log"] not in sys.argv[4:]:
            continue
        out = folder / f"{run['run']}.json.gz"
        if not out.exists():
            started = time.time()
            sessions = read(run, wanted)
            out.write_bytes(gzip.compress(json.dumps({"model": run["model"], "sessions": sessions}).encode()))
            print(f"{run['model']:26} {len(sessions)} tasks, {time.time() - started:.0f} s", flush=True)


if __name__ == "__main__":
    main()
