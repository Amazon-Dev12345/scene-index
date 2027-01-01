"""Standalone offline scene review page."""

import json


def render(data):
    # Prevent arbitrary labels from terminating the script element.
    payload = json.dumps(data, ensure_ascii=True).replace("<", r"\u003c")
    return PAGE.replace("__REPORT__", payload)


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Scene Index · Localization review</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#faf8f6;color:#321e36;font:15px/1.5 system-ui,sans-serif}
main{width:min(1150px,93%);margin:36px auto}
header,nav,footer,.actions,.meta{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header,footer{justify-content:space-between}
header{background:#381f40;color:white;border-radius:20px;padding:clamp(20px,4vw,48px)}
h1,h2,p{margin:0}
h1{font:normal clamp(40px,6vw,68px)/1.15 Georgia,serif;letter-spacing:-.04em}
header p{color:#edd9e6;margin-top:8px}
small{font:600 11px system-ui;letter-spacing:.16em;text-transform:uppercase;color:#f6bfaa}
button,input,select{font:inherit;color:inherit;background:white;border:1px solid #dcd3db;border-radius:9px;padding:9px 13px;max-width:100%}
button,select{cursor:pointer;font-size:14px;font-weight:550}
button:hover,select:hover{border-color:#9c6892;background:#f8edf7}
:focus-visible{outline:3px solid #c06f38;outline-offset:3px}
header button{background:transparent;border-color:#947594}
header button:hover{background:#603e63}
#export,#export:hover{color:#321e36;background:#ffceb9;border-color:transparent}
nav{margin:26px 0 14px;gap:6px}
nav button{background:transparent;border-color:transparent}
[aria-pressed=true],[aria-pressed=true]:hover{background:#512d56;color:white}
input{margin-left:auto;width:260px}
footer,.note,code{font-size:13px;color:#705f71}
footer{padding:0 3px 14px}
article{display:grid;grid-template-columns:1.15fr 1fr 215px;align-items:center;gap:24px;padding:22px;border-bottom:1px solid #ede5e9}
article:last-child{border:0}
section{background:white;border:1px solid #e8dfe5;border-radius:16px}
article>div{min-width:0;overflow-wrap:anywhere}
h2{font:normal 23px/1.25 Georgia,serif;margin:10px 0 6px;white-space:pre-wrap}
.tag{font-size:12px;font-weight:650;padding:3px 9px;border-radius:20px;background:#eee7f6;color:#68408b}
.review{background:#fff0d3;color:#844514}
.missing,.rejected{background:#ffe5ea;color:#973052}
.matched,.assigned{background:#def4eb;color:#16634e}
.scenes,.controls{display:grid;gap:9px}
.scene{display:grid;grid-template-columns:110px minmax(0,1fr);align-items:center;text-align:left;gap:12px;padding:5px;border-color:#eee7ee}
.scene img{width:100%;height:68px;object-fit:contain;background:#25182b;border-radius:5px}
.scene span{overflow-wrap:anywhere}
.scene b{display:block;color:#77547d;font-size:12px}
.controls button{flex:1;padding:8px}
dialog{border:none;border-radius:16px;width:min(920px,94%);color:inherit}
dialog::backdrop{background:#231225cc}
.viewport{overflow:auto;max-height:70vh;background:#25182b;margin-top:12px}
dialog img{display:block;width:100%;max-height:70vh;object-fit:contain}
.viewport.zoomed img{width:auto;min-width:160%;max-height:none}
dialog strong{overflow-wrap:anywhere;flex:1;min-width:75px}
#empty{text-align:center;padding:36px}
@media(max-width:940px){
article{grid-template-columns:1fr 1fr}
.controls{grid-column:1/-1;grid-template-columns:minmax(0,1fr) auto}
input{order:-1;width:100%}
}
@media(max-width:650px){
main{margin:12px auto}
article,.controls{grid-template-columns:minmax(0,1fr);gap:14px}
nav button{padding:7px}
article{padding:17px}
}
</style>
</head>
<body>
<main>
<header>
<div><small>Game localization &nbsp; / &nbsp; Review</small><h1>Scene Index</h1><p id="summary"></p></div>
<div class="actions"><button id="save">Save HTML copy</button><button id="export">Download JSON ↓</button></div>
</header>
<nav aria-label="Filter by status"><input id="search" type="search" placeholder="Search ID, text or scene…" aria-label="Search ID, text or scene"></nav>
<footer><span id="count" role="status"></span><span>Open a preview to enlarge it. Save an HTML copy to keep edits.</span></footer>
<section aria-label="String matches"></section>
<p id="empty" hidden>No strings match these filters.</p>
<noscript>Enable JavaScript to review scenes.</noscript>
</main>
<dialog aria-label="Scene preview">
<div class="actions"><strong></strong><button id="zoom" aria-pressed="false">Zoom in</button><button id="close">Close</button></div>
<div class="viewport" tabindex="0" role="region" aria-label="Screenshot preview"><img alt=""></div>
</dialog>
<script id="data" type="application/json">__REPORT__</script>
<script>
"use strict";
const $ = selector => document.querySelector(selector);
const report = JSON.parse($("#data").textContent);
const {rows, images} = report;
const scenes = new Map(images.map(image => [image.name, image]));
const labels = {all:"All",review:"Needs review",missing:"Missing",matched:"Matched",
                assigned:"Assigned",rejected:"Rejected"};
let filter = "all";

function element(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function action(text, handler, cls) {
  const button = element("button", text, cls);
  button.onclick = handler;
  return button;
}

const dialog = $("dialog");
const viewport = $(".viewport");
$("#close").onclick = () => dialog.close();
function setZoom(zoomed) {
  viewport.classList.toggle("zoomed", zoomed);
  viewport.scrollTo(0, 0);
  $("#zoom").setAttribute("aria-pressed", String(zoomed));
  $("#zoom").textContent = zoomed ? "Fit preview" : "Zoom in";
}
$("#zoom").onclick = () => setZoom(!viewport.classList.contains("zoomed"));
function preview(name) {
  const scene = scenes.get(name);
  const button = action("", () => {
    $("dialog img").src = scene.thumbnail;
    $("dialog strong").textContent = name;
    setZoom(false);
    dialog.showModal();
  }, "scene");
  const img = element("img");
  img.alt = "";
  img.loading = "lazy";
  img.src = scene.thumbnail;
  button.append(img);
  return button;
}

function status(row) {
  return row.decision?.status ?? row.status;
}
function selection(row) {
  if (row.decision) return row.decision.image;
  return row.status === "matched" ? row.matches[0].image : null;
}

function card(row, index) {
  const article = element("article");
  const info = element("div");
  const meta = element("div", undefined, "meta");
  const state = status(row);
  meta.append(element("span", labels[state], "tag " + state),
              element("code", "#" + (index + 1) + " · " + row.id));
  info.append(meta, element("h2", row.text), element("p", row.reason, "note"));

  const gallery = element("div", undefined, "scenes");
  const selected = selection(row);
  const names = new Set(row.matches.map(hit => hit.image));
  if (selected) names.add(selected);
  for (const name of names) {
    const hit = row.matches.find(match => match.image === name);
    const button = preview(name);
    const caption = element("span", name);
    caption.append(element("b", (name === selected ? "✓ " : "") +
                   (hit ? hit.score + "% · " + hit.excerpt : "Manual selection")));
    button.append(caption);
    gallery.append(button);
  }
  if (!names.size) gallery.append(element("p", "No preview available", "note"));

  const controls = element("div", undefined, "controls");
  const select = element("select");
  select.setAttribute("aria-label", "Assign scene for row " + (index + 1));
  select.add(new Option("Assign scene…", "", true, true));
  select.options[0].disabled = true;
  for (const name of names) {
    select.add(new Option(name, name));
  }
  // Avoid creating one option per screenshot for every row in the document.
  function offerOtherScenes() {
    for (const name of scenes.keys()) {
      if (!names.has(name)) select.add(new Option(name, name));
    }
    select.removeEventListener("focus", offerOtherScenes);
    select.removeEventListener("pointerdown", offerOtherScenes);
  }
  select.addEventListener("focus", offerOtherScenes);
  select.addEventListener("pointerdown", offerOtherScenes);
  if (state === "assigned") select.value = selected;
  function decide(value) {
    row.decision = value;
    draw(index);
  }
  select.onchange = () => decide({status:"assigned", image:select.value});
  const actions = element("div", undefined, "actions");
  if (state !== "rejected") {
    actions.append(action("Reject", () => decide({status:"rejected", image:null})));
  }
  if (row.decision) actions.append(action("Reset", () => decide(undefined)));
  controls.append(select, actions);
  article.append(info, gallery, controls);
  return article;
}

for (const key of Object.keys(labels)) {
  const button = action("", () => { filter = key; draw(); });
  button.dataset.filter = key;
  $("nav").append(button);
}
function draw(focusIndex = null) {
  let focusCard;
  const query = $("#search").value.trim().toLowerCase();
  const counts = {all:rows.length};
  const cards = document.createDocumentFragment();
  rows.forEach((row, i) => {
    const state = status(row);
    counts[state] = (counts[state] || 0) + 1;
    if (filter !== "all" && filter !== state) return;
    if (query && ![row.id,row.text,selection(row),...row.matches.map(hit => hit.image)]
        .some(value => value?.toLowerCase().includes(query))) return;
    const article = card(row, i);
    cards.append(article);
    if (focusIndex !== null && i >= focusIndex && !focusCard) focusCard = article;
  });
  document.querySelectorAll("nav button").forEach(button => {
    const key = button.dataset.filter;
    button.textContent = labels[key] + " " + (counts[key] || 0);
    button.setAttribute("aria-pressed", key === filter);
  });
  $("#summary").textContent = rows.length + " strings · " + images.length +
    " screenshots · " + ((counts.assigned || 0) + (counts.rejected || 0)) + " reviewed";
  $("#count").textContent = "Showing " + cards.childElementCount + " of " + rows.length;
  $("#empty").hidden = !!cards.childElementCount;
  $("section").replaceChildren(cards);
  if (focusIndex !== null) (focusCard?.querySelector("select") ?? $("#search")).focus();
}
$("#search").oninput = () => draw();
draw();

function download(name, content, type) {
  const link = element("a");
  link.href = URL.createObjectURL(new Blob([content], {type}));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}
$("#export").onclick = () => {
  const mapping = rows.map((row, i) => ({
    row:i + 1, id:row.id, text:row.text, status:status(row), image:selection(row)
  }));
  download("scene-mapping.json", JSON.stringify({rows:mapping}, null, 2), "application/json");
};
$("#save").onclick = () => {
  const copy = document.documentElement.cloneNode(true);
  copy.querySelector("section").replaceChildren();
  copy.querySelectorAll("nav button").forEach(button => button.remove());
  copy.querySelector("dialog img").removeAttribute("src");
  copy.querySelector("#data").textContent = JSON.stringify(report).replaceAll("<", "\\u003c");
  download("scene-review.html", "<!doctype html>\n" + copy.outerHTML, "text/html");
};
</script>
</body>
</html>
"""
