"use strict";
const $ = id => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";
const BIG = 20, SMALL = 4, GAP = 2, THIN = 1;   // row heights and gaps, in pixels
const LABEL = 19;                                // room for a name above its row on phones
const phone = matchMedia("(max-width: 560px)");
const state = { words: 4, task: 0, runs: [], tasks: [] };

const short = id => id.split("__")[1];
const make = (tag, props = {}, parent) => { const e = Object.assign(document.createElement(tag), props); parent?.append(e); return e; };
const draw = (tag, attrs, parent) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); parent.append(e); return e; };
const recited = (task, run) => task.comments.some(c => c.words >= state.words && c.runs.includes(run));

function label(run) {
  const extra = run.tool === "Codex CLI" ? " in Codex CLI" : "";
  return run.model + extra;
}

// Two runs of the same model with the same setup need something to tell them apart.
function repeated(run) {
  const setup = r => [r.model, r.run_by, r.tool, r.setting].join();
  return state.runs.filter(r => setup(r) === setup(run)).length > 1;
}

function by(run) {
  return run.run_by === "Epoch AI" ? "Epoch AI" : "OpenHands";
}

// Names of the models behind some runs. A model that ran more than once says how often it did it.
function writers(ids) {
  const names = [...new Set(ids.map(i => label(state.runs[i])))].map(name => {
    const all = state.runs.filter(r => label(r) === name), n = all.filter(r => ids.includes(r.id)).length;
    if (all.length === 1) return name;
    return `${name} (${n < all.length ? `${n} of ${all.length} runs` : n === 2 ? "both runs" : `all ${n} runs`})`;
  });
  return names.length < 2 ? names.join("") : names.slice(0, -1).join(", ") + " and " + names.at(-1);
}

function layout() {
  let y = 0;
  state.big = state.runs.filter(r => +r.recited_4 >= 8).length;
  state.runs.forEach((run, i) => {
    const h = i < state.big ? BIG : SMALL;
    if (i === state.big) y += 12;
    if (phone.matches && i <= state.big) y += LABEL;
    run.y = y; run.h = h;
    y += h + (i < state.big ? GAP : THIN);
  });
  state.height = y;
}

function wall() {
  const svg = $("cells"), names = $("names");
  svg.replaceChildren(); names.replaceChildren();
  svg.setAttribute("viewBox", `0 0 ${state.tasks.length} ${state.height}`);
  svg.setAttribute("height", state.height);
  names.style.height = state.height + "px";
  const width = state.tasks.length;
  for (const run of state.runs) {
    draw("rect", { class: "track", x: 0, y: run.y, width, height: run.h }, svg);
    state.tasks.forEach((task, x) => {
      if (recited(task, run.id)) draw("rect", { class: "lit", x: x + .06, y: run.y, width: .88, height: run.h }, svg);
    });
  }
  state.pick = draw("rect", { class: "pick", y: 0, width: 1, height: state.height }, svg);
  let last = "";
  state.runs.slice(0, state.big).forEach(run => {
    const text = label(run) === last ? "again, other team" : label(run);
    last = label(run);
    const s = make("span", { className: "top", textContent: text }, names);
    s.style.top = (phone.matches ? run.y - LABEL / 2 : run.y + run.h / 2) + "px";
  });
  const rest = make("span", { textContent: `${state.runs.length - state.big} other runs` }, names), first = state.runs[state.big].y;
  rest.style.top = (phone.matches ? first - LABEL / 2 : (first + state.height) / 2) + "px";
}

function table() {
  const body = $("runs").tBodies[0], n = state.words;
  body.replaceChildren();
  const share = r => r["recited_" + n] / r["of_" + n];
  const sorted = [...state.runs].sort((a, b) => share(b) - share(a) || a.id - b.id);
  for (const run of sorted) {
    const tr = make("tr", {}, body);
    const name = make("td", { textContent: run.model }, tr);
    const extra = [run.tool === "Codex CLI" && "in Codex CLI", run.setting && run.setting + " effort", repeated(run) && `scored ${run.score}%`].filter(Boolean).join(", ");
    if (extra) name.append(" ", make("small", { textContent: extra }));
    make("td", { textContent: by(run) }, tr);
    make("td", { className: "number", textContent: `${run["recited_" + n]} of ${run["of_" + n]}` }, tr);
    const bar = draw("svg", { viewBox: "0 0 60 9", preserveAspectRatio: "none", "aria-hidden": "true" }, make("td", {}, tr));
    draw("rect", { width: 100 * share(run), height: 9 }, bar);
  }
}

function show(index, keepHash) {
  state.task = (index + state.tasks.length) % state.tasks.length;
  const task = state.tasks[state.task];
  $("task").hidden = false;
  $("id").textContent = short(task.task);
  $("year").textContent = task.year;
  $("fix").href = `https://github.com/${task.repo}/pull/${task.pr}`;
  const list = $("comments");
  list.replaceChildren();
  $("task").scrollTop = 0;
  for (const comment of task.comments) {
    const counts = comment.words >= state.words, lit = counts && comment.runs.length > 0;
    const div = make("div", { className: "comment" + (lit ? " lit" : "") }, list);
    make("pre", { textContent: comment.lines.map(l => ("# " + l).trimEnd()).join("\n") }, div);
    make("p", { textContent: !counts ? `Only ${comment.words} words, not counted at this setting.` : lit ? "Word for word: " + writers(comment.runs) : "Nobody wrote this one." }, div);
  }
  state.pick.setAttribute("x", state.task);
  const known = state.tasks.filter(t => t.comments.some(c => c.runs.length)).length;
  $("position").textContent = state.task < known ? `${state.task + 1} of the ${known} that somebody recited` : "nobody recited this one";
  if (!keepHash) history.replaceState(null, "", "#" + short(task.task));
}

function readout(run) {
  const p = $("row"), n = state.words;
  p.replaceChildren();
  make("b", { textContent: label(run) }, p);
  make("span", { textContent: `run by ${by(run)}` }, p);
  make("span", { textContent: `${run["recited_" + n]} of ${run["of_" + n]} tasks` }, p);
  make("span", { textContent: `test score ${run.score}%` }, p);
}

function pointer(event) {
  const box = $("cells").getBoundingClientRect();
  const y = (event.clientY - box.top) * state.height / box.height;
  const x = Math.floor((event.clientX - box.left) / box.width * state.tasks.length);
  readout(state.runs.findLast(r => r.y <= y) ?? state.runs[0]);
  if (event.type !== "click") return;
  show(Math.max(0, Math.min(state.tasks.length - 1, x)));
  $("task").scrollIntoView({ block: "nearest", behavior: "smooth" });
}

function setWords(n) {
  state.words = n;
  for (const b of document.querySelectorAll("[data-words]")) b.setAttribute("aria-pressed", +b.dataset.words === n);
  wall(); table(); show(state.task, true); readout(state.runs[0]);
}

function fromHash() {
  const i = state.tasks.findIndex(t => short(t.task) === decodeURIComponent(location.hash.slice(1)));
  return i;
}

async function start() {
  const [csv, tasks] = await Promise.all([fetch("data/runs.csv").then(r => r.text()), fetch("data/tasks.json").then(r => r.json())]);
  const [head, ...rows] = csv.trim().split("\n").map(l => l.split(","));
  state.runs = rows.map((cells, id) => Object.assign(Object.fromEntries(head.map((h, i) => [h, cells[i]])), { id }));
  state.tasks = tasks;
  $("shown").textContent = state.runs.reduce((s, r) => s + +r.comments_shown_before, 0);
  layout();
  const asked = fromHash(), first = tasks.findIndex(t => short(t.task) === "xarray-3095");
  state.task = asked >= 0 ? asked : first;
  setWords(4);
  phone.addEventListener("change", () => { layout(); setWords(state.words); });
  $("cells").addEventListener("pointermove", pointer);
  $("cells").addEventListener("click", pointer);
  $("next").onclick = () => show(state.task + 1);
  $("previous").onclick = () => show(state.task - 1);
  for (const b of document.querySelectorAll("[data-words]")) b.onclick = () => setWords(+b.dataset.words);
  addEventListener("hashchange", () => { const i = fromHash(); if (i >= 0) show(i, true); });
}

start();
