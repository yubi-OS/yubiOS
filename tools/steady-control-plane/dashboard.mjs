// SPDX-License-Identifier: LGPL-2.1-or-later
// No tenant data is interpolated into the shell. All API values enter the DOM as text.
export function dashboard(nonce) {
  if (typeof nonce !== "string" || !/^[A-Za-z0-9+/_-]+=*$/.test(nonce)) throw new TypeError("Invalid nonce");
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<title>Fleet inventory · yubiOS</title>
<style nonce="${nonce}">${styles}</style>
</head>
<body>
<header><div class="wrap bar">
  <svg class="brand" viewBox="0 0 32 32" aria-hidden="true">
    <path fill="#c4a8ff" d="M1 5h7l8 11L24 5h7L19 22l-1 7h-6l1-8z"/>
    <circle cx="16" cy="6" r="3" fill="#69e2c4"/>
  </svg>
  <strong>yubiOS</strong><span class="product">Steady Control Plane</span>
  <span class="env">Staging</span>
</div></header>
<main class="wrap">
  <div class="bar heading">
    <div><h1>Fleet inventory</h1><p>Read-only device reports · Owner-held signing keys</p></div>
    <div class="bar actions">
      <button id="refresh" type="button"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 11a8 8 0 1 0-1.5 6M20 4v7h-7"/></svg>Refresh</button>
      <button id="pair" class="primary" type="button" disabled><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v16M4 12h16"/></svg>Pair device</button>
    </div>
  </div>
  <p id="notice" role="status">Loading inventory…</p>
  <p id="error" class="error" role="alert" hidden></p>
  <section id="empty" class="panel" hidden>
    <div class="intro">
      <svg viewBox="0 0 340 185" class="art" aria-hidden="true">
        <g stroke="#34394d" fill="none"><ellipse cx="170" cy="90" rx="155" ry="66"/><ellipse cx="170" cy="90" rx="132" ry="47"/></g>
        <g stroke="#947acf" stroke-width="2" fill="none" stroke-dasharray="4 5"><path d="M69 72l87 26 117-7"/></g>
        <g stroke="#a896e3" stroke-width="2" fill="#24253b">
          <rect x="31" y="46" width="54" height="34" rx="4"/><path d="M58 81v9m-15 0h30"/>
          <rect x="247" y="71" width="56" height="19" rx="4"/><rect x="247" y="93" width="56" height="19" rx="4"/>
          <path d="M170 26l48 19v34q0 41-48 66-48-25-48-66V45z"/>
        </g>
        <path fill="#c4a8ff" d="M170 39l37 14v26q0 33-37 54-37-21-37-54V53z"/>
        <g fill="#24253b"><circle cx="170" cy="76" r="11"/><path d="M165 81h10l2 22h-14z"/></g>
        <g fill="#69e2c4"><circle cx="43" cy="58" r="3"/><circle cx="291" cy="80" r="3"/><circle cx="291" cy="102" r="3"/></g>
      </svg>
      <h2>No devices enrolled</h2>
      <p>Pair your first machine to see its OS, boot settings and last report here.</p>
    </div>
    <div class="steps">
      <h2>How pairing works</h2>
      <ol>
        <li><b>Prepare a client certificate</b><p>Run <span class="mono">python3 scp_agent.py init-tls</span> on the device. Send only the CSR to the operator for certificate issuance.</p></li>
        <li><b>Pair with a one-time code</b><p>Select Pair device and enter the code in the local agent. Use the client certificate for the connection.</p></li>
        <li><b>Compare fingerprints</b><p>Approve the device only after the full fingerprint matches its local display.</p></li>
      </ol>
    </div>
  </section>
  <section id="inventory" hidden>
    <dl class="metrics panel">
      <div><dt>Total devices</dt><dd id="total"></dd></div>
      <div><dt>Active</dt><dd id="active"></dd></div>
      <div><dt>Awaiting approval</dt><dd id="pending"></dd></div>
      <div><dt>Revoked</dt><dd id="revoked"></dd></div>
    </dl>
    <div class="panel devices">
      <div class="bar toolbar">
        <div class="search">
          <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg>
          <input id="search" type="search" placeholder="Search devices, OS or digest" aria-label="Search inventory">
        </div>
        <select id="filter" aria-label="Enrollment status">
          <option value="">All statuses</option><option value="pending">Awaiting approval</option>
          <option value="active">Active</option><option value="revoked">Revoked</option>
        </select>
      </div>
      <div class="grid columns" aria-hidden="true">
        <span>Device</span><span>Enrollment</span><span>System</span><span>Secure Boot</span><span>Last report</span>
      </div>
      <div id="rows"></div>
      <p id="none" hidden>No matching devices. Try changing your search or status filter.</p>
      <div class="bar foot"><span id="count" role="status"></span><span id="updated"></span></div>
    </div>
    <p class="hint">Active means reporting is allowed. Device observations are self-reported. Owner lockdown and boot integrity are unverified.</p>
  </section>
</main>
<dialog id="dialog" aria-labelledby="title">
  <div class="bar dialog-title">
    <h2 id="title"></h2>
    <button type="button" id="close" aria-label="Close"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M6 18 18 6"/></svg></button>
  </div>
  <div id="body"></div>
  <p id="dialogError" class="error" role="alert" hidden></p>
  <div class="bar buttons" id="buttons"></div>
</dialog>
<script nonce="${nonce}">${client}</script>
</body>
</html>`;
}

const styles = `
*{box-sizing:border-box}
[hidden]{display:none!important}
:root{--bg:#0d1018;--panel:#161a25;--rule:#2c3141;--muted:#aab1c6;--orchid:#c6adff;--mint:#72e0c2;--amber:#ffca82;--red:#ff9ba7}
body{margin:0;background:var(--bg);color:#f3f4ff;font:15px/1.5 system-ui,sans-serif}
.wrap{width:min(1160px,92%);margin:auto}
.bar,button{display:flex;align-items:center;gap:10px}
header{background:#11141e;border-bottom:1px solid var(--rule)}
header .bar{height:74px}
.brand{width:30px;height:30px}
strong{font-size:21px;letter-spacing:-1px}
.product{border-left:1px solid #404659;margin-left:8px;padding-left:18px;color:#c0c5d9}
.env,.badge{display:inline-flex;align-items:center;gap:7px;padding:4px 10px;border-radius:20px;font-size:12px;font-weight:600;width:fit-content}
.env{margin-left:auto;color:var(--orchid);background:#29223e;border:1px solid #44355f}
.heading{justify-content:space-between;margin:52px 0 30px;flex-wrap:wrap;gap:20px}
h1,h2,p,dl,dd,ol{margin:0}
h1{font-size:clamp(30px,4vw,40px);letter-spacing:-.045em;line-height:1.2}
h2{font-size:22px;letter-spacing:-.03em}
p,.foot,dt{color:var(--muted)}
p{margin-top:6px}
#notice,.error{margin:0 0 18px}
#notice{color:var(--mint)}
.error{color:var(--red);overflow-wrap:anywhere}
button,input,select{font:inherit;font-size:14px;color:inherit;border-radius:9px;border:1px solid #373e51;background:#1c2230;padding:0 16px;min-height:42px}
button,select{cursor:pointer}
button{justify-content:center;font-weight:600}
button:disabled{opacity:.48;cursor:default}
button:hover:enabled,select:hover{background:#262e40}
:focus-visible{outline:2px solid var(--orchid);outline-offset:3px}
button svg,.search svg{width:18px;height:18px;stroke:currentColor;stroke-width:1.8;stroke-linejoin:round;stroke-linecap:round;fill:none}
.primary{background:var(--orchid);color:#201435;border-color:transparent}
.primary:hover:enabled{background:#dac8ff}
.danger{color:var(--red);border-color:#763848;background:#321d2a}
.danger:hover:enabled{background:#492633}
.panel,dialog{background:var(--panel);border-radius:16px;border:1px solid var(--rule)}
#empty{display:grid;grid-template-columns:1fr 1fr;overflow:hidden}
.intro,.steps{padding:clamp(25px,4vw,64px);display:flex;flex-direction:column;justify-content:center}
.intro{text-align:center;align-items:center;background:radial-gradient(ellipse at 50% 40%,#262439 0%,#161924 68%)}
.intro p{max-width:355px}
.art{width:min(340px,100%);margin-bottom:14px}
.steps{border-left:1px solid var(--rule)}
ol{list-style:none;padding:0;counter-reset:steps}
li{counter-increment:steps;margin-top:24px;position:relative;padding-left:48px}
li:before{content:counter(steps);position:absolute;left:0;top:1px;width:30px;height:30px;display:grid;place-items:center;background:#2b2542;color:var(--orchid);border-radius:50%;font-weight:600}
li p{margin-top:2px;font-size:14px}
.metrics{display:grid;grid-template-columns:repeat(4,1fr);padding:22px 0;margin-bottom:22px}
.metrics div{padding:0 24px}
.metrics div+div{border-left:1px solid var(--rule)}
.metrics dt{font-size:14px}
.metrics dd{font-size:30px;font-weight:600;letter-spacing:-.04em}
#active{color:var(--mint)}
#pending{color:var(--amber)}
#revoked{color:var(--muted)}
.devices{overflow:hidden}
.toolbar,.foot{padding:18px 22px;justify-content:space-between}
.search{position:relative;flex:1;max-width:390px}
.search svg{position:absolute;left:14px;top:12px;color:var(--muted)}
input[type=search]{padding-left:40px;width:100%;background:var(--bg)}
input::placeholder{color:var(--muted)}
select{padding:0 9px}
.grid{display:grid;grid-template-columns:1.35fr 1fr 1.25fr .85fr 1fr 16px;gap:16px;align-items:center}
.columns,.row{padding:16px 22px;border-top:1px solid var(--rule)}
.columns{font-size:12px;letter-spacing:.03em;color:var(--muted);background:#131722}
.row{width:100%;border-width:1px 0 0;border-radius:0;background:none;text-align:left;font-weight:400}
.row span:not(.badge){display:block;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.row small,.foot,.hint{color:var(--muted);font-size:13px}
.row small{display:block}
.row:focus-visible{outline-offset:-3px}
.row:after{content:'›';font-size:22px;color:var(--muted)}
.badge{background:#282f40;color:#c5cde3}
.badge.active{background:#16362f;color:var(--mint)}
.badge.pending{background:#372d22;color:var(--amber)}
.badge:before{content:'';background:currentColor;border-radius:50%;height:6px;width:6px}
.foot{border-top:1px solid var(--rule);flex-wrap:wrap}
#none{padding:40px 20px;text-align:center}
.hint{margin:18px 0 35px}
dialog{color:inherit;width:min(550px,94%);max-height:90dvh;padding:24px;box-shadow:0 25px 80px #0008}
dialog::backdrop{background:#060813c9}
.dialog-title,.buttons{justify-content:space-between}
#close{min-height:36px;width:36px;padding:0}
#body{margin:18px 0 22px;overflow-wrap:anywhere}
.buttons{flex-wrap:wrap}
.buttons:empty{display:none}
code,.mono{font:14px/1.6 ui-monospace,monospace}
code{display:block;padding:12px;background:var(--bg);border-radius:8px;margin:8px 0 16px;user-select:all}
.code{font-size:18px;color:var(--orchid)}
.facts{margin:15px 0;font-size:14px}
.facts div{display:grid;grid-template-columns:32% 1fr;gap:12px;border-bottom:1px solid var(--rule);padding:8px 0}
.facts dd{min-width:0}
label{display:flex;align-items:flex-start;gap:9px;cursor:pointer}
input[type=checkbox]{accent-color:var(--orchid);width:18px;min-height:18px;flex:none}
@media(max-width:840px){
  #empty{grid-template-columns:1fr}
  .steps{border:0;border-top:1px solid var(--rule)}
  .art{max-width:245px}
  .heading{margin-top:30px}
  .metrics div{padding:0 15px}
  .columns{display:none}
  .row{grid-template-columns:1fr auto;gap:7px 12px;padding:16px}
  .row:after,.row .boot{display:none!important}
  .row .last{font-size:13px;color:var(--muted)}
  .row .badge{justify-self:end}
  .last{text-align:right}
}
@media(max-width:610px){
  header .bar{height:60px;gap:6px}
  .brand{width:24px}
  strong{font-size:18px}
  .product{font-size:12px;margin-left:4px;padding-left:10px}
  .env{font-size:11px;padding:3px 7px}
  .heading p{font-size:13px}
  .actions{width:100%}
  .actions button{flex:1;padding:0 10px}
  .metrics{grid-template-columns:1fr 1fr;padding:12px 0;row-gap:12px}
  .metrics div:nth-child(3){border:none}
  .metrics dt{font-size:13px}
  .metrics dd{font-size:24px}
  .toolbar{display:grid;padding:14px;grid-template-columns:1fr}
  .search{max-width:none}
  .foot{padding:12px 16px}
  dialog{padding:18px}
  .buttons button{flex:auto}
}
`;

const client = String.raw`
"use strict";
const $ = id => document.getElementById(id);
const dialog = $("dialog"), body = $("body"), buttons = $("buttons");
const labels = {pending: "Pending", active: "Active", revoked: "Revoked"};
let devices = [], snapshot = 0, timer, submitting = false;
const node = (tag, text, cls) => {
  const el = document.createElement(tag);
  el.textContent = text;
  if (cls) el.className = cls;
  return el;
};
const date = time => time ? new Date(time * 1000).toLocaleString() : "Never";
const flag = value => value === true ? "Enabled" : value === false ? "Disabled" : "Unknown";
function relative(time) {
  if (!time) return "Never";
  const age = Math.max(snapshot - time, 0);
  if (age < 60) return "Just now";
  if (age < 3600) return Math.floor(age / 60) + "m ago";
  if (age < 86400) return Math.floor(age / 3600) + "h ago";
  return Math.floor(age / 86400) + "d ago";
}
async function api(path, payload) {
  const options = {cache: "no-store", redirect: "error", mode: "same-origin", credentials: "same-origin"};
  if (payload) Object.assign(options, {
    method: "POST", headers: {"Content-Type":"application/json", "X-SCP-Request":"1"},
    body: JSON.stringify(payload)
  });
  let result, response;
  try {
    response = await fetch(path, options);
    result = await response.json();
  } catch {
    throw new Error("Cannot reach the service. Check your connection or reload to sign in again.");
  }
  if (!response.ok) throw new Error(result.error || "Request failed. Refresh and try again.");
  return result;
}

function render() {
  const query = $("search").value.trim().toLowerCase();
  const filter = $("filter").value;
  const rows = document.createDocumentFragment();
  let count = 0;
  for (const d of devices) {
    if (filter && filter !== d.status) continue;
    const i = d.inventory;
    if (query && ![d.id, d.fingerprint, i?.arch, i?.osVersion, i?.kernel, i?.oci, i?.bootId]
      .some(s => s?.toLowerCase().includes(query))) continue;
    const row = node("button", "", "grid row");
    row.type = "button";
    row.addEventListener("click", () => details(d));
    const name = node("span", d.id, "mono");
    name.append(node("small", d.fingerprint.slice(0, 12) + "…"));
    const system = node("span", i?.osVersion || "No inventory");
    if (i) system.append(node("small", i.arch));
    const last = node("span", relative(d.lastSeen), "last");
    last.title = date(d.lastSeen);
    row.append(name, node("span", labels[d.status], "badge " + d.status), system,
      node("span", flag(i?.secureBoot), "boot"), last);
    rows.append(row);
    count++;
  }
  $("rows").replaceChildren(rows);
  $("none").hidden = count > 0;
  $("count").textContent = count + " of " + devices.length + " devices";
}

async function load(message = "") {
  if ($("refresh").disabled) return;
  $("refresh").disabled = $("pair").disabled = true;
  $("rows").inert = true;
  $("error").hidden = true;
  $("notice").hidden = false;
  $("notice").textContent = "Loading inventory…";
  try {
    const inventory = new Map(), cursors = new Set();
    let cursor = null, now;
    do {
      const result = await api("/v1/fleet" + (cursor ? "?cursor=" + encodeURIComponent(cursor) : ""));
      now = result.now;
      for (const item of result.devices) inventory.set(item.id, item);
      cursor = result.nextCursor;
      if (cursor && cursors.has(cursor)) throw new Error("Incomplete inventory. Refresh and try again.");
      cursors.add(cursor);
    } while (cursor);
    devices = Array.from(inventory.values());
    snapshot = now;
    $("inventory").hidden = devices.length === 0;
    $("empty").hidden = devices.length > 0;
    $("total").textContent = devices.length;
    for (const key of Object.keys(labels)) {
      $(key).textContent = devices.filter(d => d.status === key).length;
    }
    $("updated").textContent = "Updated " + date(snapshot);
    render();
    $("notice").textContent = message;
    $("notice").hidden = !message;
    $("pair").disabled = false;
    $("rows").inert = false;
  } catch (err) {
    $("notice").hidden = true;
    $("error").hidden = false;
    $("error").textContent = (snapshot ? "Previous snapshot. " : "") + err.message;
  } finally {
    $("refresh").disabled = false;
  }
}

function action(label, run, cls) {
  const button = node("button", label, cls);
  button.type = "button";
  button.addEventListener("click", run);
  buttons.append(button);
  return button;
}
function panel(title) {
  body.replaceChildren();
  buttons.replaceChildren();
  $("dialogError").hidden = true;
  $("title").textContent = title;
  if (!dialog.open) dialog.showModal();
  $("close").focus();
}
async function submit(run) {
  if (submitting) return;
  submitting = true;
  $("close").disabled = true;
  buttons.inert = true;
  $("dialogError").hidden = true;
  try {
    await run();
  } catch (err) {
    $("dialogError").textContent = err.message;
    $("dialogError").hidden = false;
  } finally {
    submitting = false;
    $("close").disabled = false;
    buttons.inert = false;
  }
}
function confirm(d, kind) {
  const approve = kind === "approve";
  panel(approve ? "Approve device" : "Revoke device");
  body.append(node("b", d.id), node("p", "Reporting key fingerprint · SHA-256"), node("code", d.fingerprint));
  const label = node("label", "");
  const checkbox = document.createElement("input");
  checkbox.type = "checkbox";
  label.append(checkbox, node("span", approve ?
    "I compared the full fingerprint above with the one shown on the device. They match." :
    "Block all further reports from this key. Local boot, signing and recovery stay available."));
  body.append(label);
  action("Cancel", () => details(d));
  const accept = action(approve ? "Approve device" : "Revoke device", () => submit(async () => {
    if (!checkbox.checked) return;
    await api("/v1/devices/" + encodeURIComponent(d.id) + "/" + kind, {fingerprint: d.fingerprint});
    dialog.close();
    load(approve ? "Device approved. Waiting for its next report." : "Device revoked.");
  }), approve ? "primary" : "danger");
  accept.disabled = true;
  checkbox.addEventListener("change", () => { accept.disabled = !checkbox.checked; });
}
function details(d) {
  panel("Device details");
  const i = d.inventory;
  body.append(node("span", labels[d.status], "badge " + d.status), node("p", d.id, "mono"));
  const facts = node("dl", "", "facts");
  for (const [name, value] of [
    ["Added", date(d.createdAt)], ["Last report", date(d.lastSeen)], ["Architecture", i?.arch],
    ["OS version", i?.osVersion], ["Kernel", i?.kernel], ["Secure Boot", flag(i?.secureBoot)],
    ["Owner lockdown", "Unverified"], ["Read-only /usr", flag(i?.usrReadOnly)],
    ["Boot ID", i?.bootId], ["OCI digest", i?.oci]
  ]) {
    const line = node("div", "");
    line.append(node("dt", name), node("dd", value ?? "Unknown"));
    facts.append(line);
  }
  body.append(facts, node("p", "Reporting key fingerprint · SHA-256"), node("code", d.fingerprint));
  if (d.status !== "revoked") action("Revoke…", () => confirm(d, "revoke"), "danger");
  if (d.status === "pending") action("Review for approval", () => confirm(d, "approve"), "primary");
}
function pair() {
  panel("Pair a device");
  const progress = node("p", "Generating a one-time code…");
  body.append(progress);
  submit(async () => {
    const data = await api("/v1/pairings", {}).finally(() => progress.remove());
    if (data.deviceOrigin !== "https://scp-devices-staging.yubi-os.com") throw new Error("Unexpected device origin.");
    const code = node("code", data.code, "code");
    body.replaceChildren(node("p", "On the device, use the operator-issued certificate from its CSR. Replace the paths below with your local files."),
      node("code", "python3 scp_agent.py --origin " + data.deviceOrigin + " --cert /path/client.pem --key /path/client.key pair"),
      node("p", "Enter this single-use code at the prompt. It is only shown here."), code,
      node("p", "Expires " + date(data.expiresAt)),
      node("p", "After pairing, refresh the fleet and compare the full key fingerprint before approving."));
    timer = setTimeout(() => { code.textContent = "Code expired"; }, Math.max(0, data.expiresAt * 1000 - Date.now()));
    action("Refresh fleet", () => { dialog.close(); load(); }, "primary");
  });
}
dialog.addEventListener("cancel", event => { if (submitting) event.preventDefault(); });
dialog.addEventListener("close", () => {
  clearTimeout(timer);
  body.replaceChildren();
  buttons.replaceChildren();
});
$("close").addEventListener("click", () => dialog.close());
$("pair").addEventListener("click", pair);
$("refresh").addEventListener("click", () => load());
$("search").addEventListener("input", render);
$("filter").addEventListener("change", render);
load();
`;
