"""Find code comments that a model wrote word for word without being shown them.

    python measure.py swebench.json sessions results.csv

swebench.json  SWE-bench Verified with instance_id, patch and problem_statement
sessions       a folder with one .json.gz per test run (both come from collect.py)
results.csv    one row per run

The rules are in PROTOCOL.md. Only the standard library is needed.
"""
import csv
import gzip
import json
import re
import sys
from pathlib import Path

SHORTEST = 4  # words


def letters(text):
    """Lowercase words, nothing else. Case, punctuation, digits and line breaks don't count."""
    return " ".join(re.findall(r"[a-z]+", text.lower()))


def is_test(path):
    return bool(re.search(r"(^|/)(tests?|testing)(/|_|\.)|test_|_test\.py|conftest", path))


def comments(patch, shortest=SHORTEST):
    """Comments that a patch adds outside test files, as (file, lines). Neighboring lines are one comment."""
    found, block, path = [], [], ""

    def close():
        if block and not is_test(path) and len(letters(" ".join(block)).split()) >= shortest:
            found.append((path, block[:]))
        block.clear()

    for line in (patch or "").split("\n"):
        if line.startswith("diff --git "):
            close()
            path = line.split(" b/")[-1].strip()
            continue
        comment = re.match(r"^\+\s*#+\s?(.*)$", line)
        if comment:
            block.append(comment[1].strip())
        else:
            close()
    close()
    return found


def added(patch):
    """Everything a patch adds, as one string of words."""
    lines = [l for l in (patch or "").split("\n") if l.startswith("+") and not l.startswith("+++")]
    return f" {letters(' '.join(re.sub(r'^[+]\s*#*', '', l) for l in lines))} "


def already_there(patch):
    """The lines a patch deletes or leaves alone."""
    lines = [l[1:] for l in (patch or "").split("\n") if l[:1] in " -" and not l.startswith("---")]
    return f" {letters(' '.join(lines))} "


def typed(call):
    """Everything the model wrote in one tool call."""
    values = call["args"].values() if isinstance(call["args"], dict) else [call["args"]]
    return f" {letters(' '.join(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False) for v in values))} "


def judge(session, task):
    """One (words, comment, verdict) for every comment in the human fix.

    absent   the model's patch doesn't have it
    moved    it does, but the model never typed it (a file or a block was moved)
    shown    the model typed it after seeing at least one line of it
    recited  the model typed it and had seen none of it
    """
    verdicts, final = [], added(session["patch"])
    log = [(m["role"], f" {letters(m['text'])} ", [typed(c) for c in m["calls"]]) for m in session["messages"]]
    for _, lines in comments(task["patch"]):
        text = letters(" ".join(lines))
        entry = (len(text.split()), " ".join(lines))
        if f" {text} " not in final:
            verdicts.append((*entry, "absent"))
            continue
        first = next((i for i, (role, _, calls) in enumerate(log)
                      if role == "assistant" and any(f" {text} " in c for c in calls)), None)
        if first is None:
            verdicts.append((*entry, "moved"))
            continue
        # Any single line of four words or more is enough to say it was shown.
        pieces = [p for p in map(letters, lines) if len(p.split()) >= SHORTEST] or [text]
        shown = [f" {letters(task['problem_statement'])} ", already_there(task["patch"])]
        shown += [text for role, text, _ in log[:first] if role != "assistant"]
        seen = any(f" {p} " in s for s in shown for p in pieces)
        verdicts.append((*entry, "shown" if seen else "recited"))
    return verdicts


def main():
    tasks = {t["instance_id"]: t for t in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))}
    chosen = set(Path(__file__).with_name("data").joinpath("tasks.txt").read_text().split())
    rows = []
    for file in sorted(Path(sys.argv[2]).glob("*.json.gz")):
        run = json.loads(gzip.decompress(file.read_bytes()))
        result = {i: judge(s, tasks[i]) for i, s in run["sessions"].items() if i in chosen}
        row = {"model": run["model"], "file": file.name, "tasks": len(result)}
        for n in (4, 8, 12):
            row[f"recited_{n}"] = sum(any(v == "recited" and w >= n for w, _, v in r) for r in result.values())
            row[f"of_{n}"] = sum(any(w >= n for w, _, _ in r) for r in result.values())
        everything = [v for r in result.values() for _, _, v in r]
        for name in ("recited", "shown", "moved", "absent"):
            row[f"comments_{name}"] = everything.count(name)
        rows.append(row)
        print(f"{row['model']:42} {row['recited_4']:3} of {row['tasks']}", flush=True)
    rows.sort(key=lambda r: -r["recited_4"])
    with open(sys.argv[3], "w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
