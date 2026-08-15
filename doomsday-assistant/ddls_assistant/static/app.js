const pages = {
  dashboard: "Operations overview",
  gather: "Gather timer",
  alliance: "Alliance desk",
  rally: "Rally launch",
  calibrate: "Click calibration",
  settings: "Console settings",
};

const moduleMeta = [
  { id: "gather", name: "Gather", blurb: "Waits for the node timer, then repeats the march clicks." },
  { id: "help", name: "Alliance help", blurb: "Help All on the interval you set." },
  { id: "donate", name: "Donate", blurb: "Alliance tech donations." },
  { id: "rally", name: "Rally", blurb: "Manual launch — enable only if you want it queued." },
];

let state = null;
let captureUntil = 0;
let captureKey = null;

const $ = (id) => document.getElementById(id);

async function api(path, payload = {}) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || res.statusText);
  return data;
}

async function refresh() {
  const res = await fetch("/api/state");
  state = await res.json();
  render();
}

function render() {
  if (!state) return;
  if (!state.disclaimer_accepted) $("disclaimer").classList.remove("hidden");
  else $("disclaimer").classList.add("hidden");

  const rt = state.runtime || {};
  const pill = $("statusPill");
  pill.textContent = rt.status || "idle";
  pill.className = "status-pill";
  if (String(rt.status).startsWith("running") || rt.status === "waiting:gather") pill.classList.add("live");
  if (rt.status === "stopped") pill.classList.add("down");
  if (rt.status === "queued" || rt.status === "armed") pill.classList.add("hot");
  $("statusEyebrow").textContent = rt.busy ? "Live sequence" : (rt.status || "Standby");

  const timer = rt.gather_timer || {};
  $("gatherClock").textContent = timer.display || "00:00:00";
  $("timerCaption").textContent = timer.running
    ? "Clicks resume when this clock reaches zero."
    : "Set the duration of your last mined node, then start the timer or enable Gather.";

  const counts = rt.counts || {};
  $("cGather").textContent = counts.gather ?? 0;
  $("cHelp").textContent = counts.help ?? 0;
  $("cDonate").textContent = counts.donate ?? 0;
  $("cRally").textContent = counts.rally ?? 0;

  const s = state.settings || {};
  const g = s.gather || {};
  if (document.activeElement && document.activeElement.tagName !== "INPUT") {
    $("gHours").value = g.hours ?? 0;
    $("gMinutes").value = g.minutes ?? 45;
    $("gSeconds").value = g.seconds ?? 0;
    $("gAuto").checked = g.auto_repeat !== false;
    $("helpInterval").value = s.help_interval_sec ?? 180;
    $("donateRepeats").value = s.donate_repeats ?? 10;
    $("donateInterval").value = s.donate_interval_sec ?? 0;
    $("jitter").value = s.jitter_px ?? 6;
    $("variance").value = s.timer_variance_pct ?? 3;
    $("moveMin").value = (s.move_duration_ms || [180, 420])[0];
    $("moveMax").value = (s.move_duration_ms || [180, 420])[1];
    $("delayMin").value = (s.step_delay_ms || [380, 920])[0];
    $("delayMax").value = (s.step_delay_ms || [380, 920])[1];
  }

  renderModules();
  renderLog();
  renderCalibration();
  renderReady("gather", $("gatherReady"));
  renderReady("rally", $("rallyReady"));
  $("mousePos").textContent = `cursor ${state.mouse ? state.mouse.join(", ") : "—"}`;

  const banner = $("captureBanner");
  if (state.capturing_key || captureKey) {
    const left = Math.max(0, Math.ceil((captureUntil - Date.now()) / 1000));
    banner.classList.remove("hidden");
    banner.textContent = left > 0
      ? `Hover the control now — capturing in ${left}s (or press F2).`
      : `Hover ${state.capturing_key || captureKey} and press F2.`;
  } else {
    banner.classList.add("hidden");
  }
}

function renderModules() {
  const enabled = (state.settings && state.settings.enabled_modules) || {};
  $("moduleToggles").innerHTML = moduleMeta.map((mod) => {
    const on = enabled[mod.id] ? "checked" : "";
    return `<label class="module">
      <div><strong>${mod.name}</strong><div class="hint">${mod.blurb}</div></div>
      <span class="switch"><input type="checkbox" data-module="${mod.id}" ${on} /><span class="slider"></span></span>
    </label>`;
  }).join("");
  $("moduleToggles").querySelectorAll("input[data-module]").forEach((el) => {
    el.addEventListener("change", async () => {
      try {
        await api("/api/modules", { [el.dataset.module]: el.checked });
        await refresh();
      } catch (err) {
        alert(err.message);
      }
    });
  });
}

function renderLog() {
  const items = (state.activity || []).slice().reverse();
  $("activityLog").innerHTML = items.map((row) => {
    const t = new Date((row.ts || 0) * 1000).toLocaleTimeString();
    return `<li class="${row.level}">${t}  ${escapeHtml(row.message)}</li>`;
  }).join("") || `<li>No activity yet.</li>`;
}

function renderCalibration() {
  const host = $("calibList");
  host.innerHTML = (state.sequences || []).map((seq) => {
    const steps = seq.steps.map((step) => {
      const ready = step.calibrated;
      const xy = step.point ? `${step.point.x}, ${step.point.y}` : "not set";
      const req = step.required ? "" : "optional · ";
      return `<div class="step">
        <div>
          <div><span class="dot ${ready ? "ok" : ""}"></span><strong>${step.label}</strong></div>
          <div class="meta">${req}${escapeHtml(step.hint)} · ${xy}</div>
        </div>
        <div class="step-actions">
          <button class="btn small" data-cal="${step.key}" type="button">Calibrate</button>
          <button class="btn small" data-cap="${step.key}" type="button">Capture now</button>
          <button class="btn small" data-test="${step.key}" type="button" ${ready ? "" : "disabled"}>Test</button>
          <button class="btn small ghost" data-clear="${step.key}" type="button">Clear</button>
        </div>
      </div>`;
    }).join("");
    const badge = seq.ready ? `<span class="ready-ok">ready</span>` : `<span class="ready-no">needs points</span>`;
    return `<div class="seq-block"><h3>${seq.name} ${badge}</h3><p class="muted">${seq.summary}</p>${steps}</div>`;
  }).join("");
}

function renderReady(id, el) {
  if (!el) return;
  const seq = (state.sequences || []).find((s) => s.id === id);
  if (!seq) return;
  el.innerHTML = seq.ready
    ? `<p class="ready-ok">Calibration complete for ${seq.name.toLowerCase()}.</p>`
    : `<p class="ready-no">Calibrate required ${seq.name.toLowerCase()} points before running.</p>`;
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[ch]));
}

document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    const page = btn.dataset.page;
    document.querySelectorAll(".page").forEach((p) => p.classList.add("hidden"));
    $(`page-${page}`).classList.remove("hidden");
    $("pageTitle").textContent = pages[page];
  });
});

$("acceptDisclaimer").addEventListener("click", async () => {
  await api("/api/disclaimer", { accepted: true });
  await refresh();
});

$("armBtn").addEventListener("click", () => api("/api/arm").then(refresh).catch(showErr));
$("stopBtn").addEventListener("click", () => api("/api/stop").then(refresh).catch(showErr));

document.querySelectorAll("[data-run]").forEach((btn) => {
  btn.addEventListener("click", () => api("/api/run", { job: btn.dataset.run }).then(refresh).catch(showErr));
});

function gatherPayload() {
  return {
    hours: Number($("gHours").value || 0),
    minutes: Number($("gMinutes").value || 0),
    seconds: Number($("gSeconds").value || 0),
    auto_repeat: $("gAuto").checked,
  };
}

$("saveGatherBtn").addEventListener("click", async () => {
  await api("/api/settings", { gather: gatherPayload() });
  await refresh();
});

async function startTimer() {
  await api("/api/gather/timer", { action: "start", ...gatherPayload() });
  await refresh();
}

$("startTimerBtn").addEventListener("click", startTimer);
$("startTimerBtn2").addEventListener("click", startTimer);
$("cancelTimerBtn").addEventListener("click", () => api("/api/gather/timer", { action: "cancel" }).then(refresh));

document.querySelectorAll("[data-preset]").forEach((chip) => {
  chip.addEventListener("click", () => {
    const [h, m, s] = chip.dataset.preset.split(":").map(Number);
    $("gHours").value = h;
    $("gMinutes").value = m;
    $("gSeconds").value = s;
  });
});

async function savePacing() {
  await api("/api/settings", {
    jitter_px: Number($("jitter").value),
    timer_variance_pct: Number($("variance").value),
    move_duration_ms: [Number($("moveMin").value), Number($("moveMax").value)],
    step_delay_ms: [Number($("delayMin").value), Number($("delayMax").value)],
    help_interval_sec: Number($("helpInterval").value),
    donate_repeats: Number($("donateRepeats").value),
    donate_interval_sec: Number($("donateInterval").value),
  });
  await refresh();
}

$("saveSettingsBtn").addEventListener("click", () => savePacing().catch(showErr));
["helpInterval", "donateRepeats", "donateInterval"].forEach((id) => {
  $(id).addEventListener("change", () => savePacing().catch(showErr));
});

$("calibList").addEventListener("click", async (ev) => {
  const btn = ev.target.closest("button");
  if (!btn) return;
  try {
    if (btn.dataset.cal) {
      captureKey = btn.dataset.cal;
      captureUntil = Date.now() + 3000;
      await api("/api/calibrate/start", { key: captureKey });
      window.setTimeout(async () => {
        try {
          await api("/api/calibrate/capture", { key: captureKey });
        } catch (_) {
          /* F2 may have captured already */
        }
        captureKey = null;
        await refresh();
      }, 3000);
    }
    if (btn.dataset.cap) await api("/api/calibrate/capture", { key: btn.dataset.cap });
    if (btn.dataset.test) await api("/api/test-click", { key: btn.dataset.test });
    if (btn.dataset.clear) await api("/api/calibrate/clear", { key: btn.dataset.clear });
    await refresh();
  } catch (err) {
    showErr(err);
  }
});

function showErr(err) {
  alert(err.message || err);
}

refresh();
setInterval(refresh, 400);
