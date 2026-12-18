/* Clear Air Window — Plan practice view */
(function () {
  const PRACTICE_API = window.A2G_PRACTICE_API || "";
  let lang = "en";
  let grounds = [
    { id: "g1", name: "Feroz Shah Kotla (Delhi)", lat: 28.6379, lon: 77.2432 },
    { id: "g2", name: "DU North Campus Ground", lat: 28.6880, lon: 77.2090 },
  ];
  let session = "nets";
  let sensitive = false;

  function bandColor(pm25) {
    if (pm25 <= 30) return "#22c55e";
    if (pm25 <= 60) return "#84cc16";
    if (pm25 <= 90) return "#eab308";
    if (pm25 <= 120) return "#f97316";
    if (pm25 <= 250) return "#ef4444";
    return "#991b1b";
  }

  function downloadIcs(title, startIso, endIso) {
    const fmt = (s) => s.replace(/[-:]/g, "").slice(0, 15);
    const ics = [
      "BEGIN:VCALENDAR",
      "VERSION:2.0",
      "BEGIN:VEVENT",
      `SUMMARY:${title}`,
      `DTSTART:${fmt(startIso)}`,
      `DTEND:${fmt(endIso)}`,
      "END:VEVENT",
      "END:VCALENDAR",
    ].join("\r\n");
    const blob = new Blob([ics], { type: "text/calendar" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "clear-air-practice.ics";
    a.click();
  }

  async function loadPlan() {
    const root = document.getElementById("practice-view");
    if (!root) return;
    const t = (window.PRACTICE_I18N && window.PRACTICE_I18N[lang]) || window.PRACTICE_I18N.en;

    root.innerHTML = `
      <div class="practice-wrap">
        <div class="practice-card">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem">
            <div>
              <h2 style="margin:0">${t.title}</h2>
              <p style="margin:0.25rem 0 0;opacity:0.8">${t.subtitle}</p>
            </div>
            <button id="p-lang-btn" type="button">${lang === "en" ? "हिन्दी" : "English"}</button>
          </div>
          <div class="practice-controls" style="margin-top:0.75rem">
            <label>${t.session}:
              <select id="p-session">
                <option value="nets" ${session === "nets" ? "selected" : ""}>Nets (AQI <= 200)</option>
                <option value="drills" ${session === "drills" ? "selected" : ""}>Fitness drills (AQI <= 150)</option>
                <option value="match" ${session === "match" ? "selected" : ""}>Full match (AQI <= 100)</option>
              </select>
            </label>
            <label><input type="checkbox" id="p-sensitive" ${sensitive ? "checked" : ""}> ${t.sensitive}</label>
            <button id="p-add-btn" type="button">+ ${t.addGround}</button>
          </div>
        </div>
        <div id="p-results" class="practice-card">Loading forecast...</div>
        <div id="p-accuracy" class="practice-card">
          <h3 style="margin-top:0">${t.accuracyTitle}</h3>
          <p style="margin:0;opacity:0.85">Station-corrected LightGBM quantile model vs persistence & raw CAMS (MAE & 10-90% range).</p>
        </div>
      </div>
    `;

    document.getElementById("p-lang-btn").onclick = () => { lang = lang === "en" ? "hi" : "en"; loadPlan(); };
    document.getElementById("p-session").onchange = (e) => { session = e.target.value; loadPlan(); };
    document.getElementById("p-sensitive").onchange = (e) => { sensitive = e.target.checked; loadPlan(); };
    document.getElementById("p-add-btn").onclick = () => {
      const name = prompt("Ground name (e.g. Siri Fort):");
      if (!name) return;
      grounds.push({ id: `g${Date.now()}`, name, lat: 28.554, lon: 77.216 });
      loadPlan();
    };

    const resEl = document.getElementById("p-results");
    if (!PRACTICE_API) {
      resEl.innerHTML = `
        <div class="practice-headline">Demo preview: ${grounds[0].name}, 06:00-08:00, PM2.5 ~75 ug/m3 (high confidence) — Outdoor OK</div>
        <p style="margin:0.5rem 0;font-size:0.9rem">Set <code>window.A2G_PRACTICE_API</code> to your deployed PracticeHttpApi URL to load live station-corrected forecasts.</p>
        <div class="practice-actions">
          <button type="button" id="p-cal-btn">${t.addCal}</button>
          <button type="button" id="p-wa-btn">${t.copyWa}</button>
        </div>
      `;
      document.getElementById("p-cal-btn").onclick = () => downloadIcs("Cricket Practice (Clear Air Window)", "2026-12-19T06:00:00", "2026-12-19T08:00:00");
      document.getElementById("p-wa-btn").onclick = () => navigator.clipboard && navigator.clipboard.writeText(`Clear Air Window: ${grounds[0].name}, 06:00-08:00`);
      return;
    }

    try {
      const r = await fetch(`${PRACTICE_API}/practice?session=${session}&sensitive=${sensitive}`);
      const data = await r.json();
      let html = `<div class="practice-headline">${data.headline}</div>`;
      for (const g of data.grounds || []) {
        const bw = g.best_window;
        const confCls = g.confidence === "High" ? "badge-high" : g.confidence === "Medium" ? "badge-medium" : "badge-low";
        html += `
          <div style="margin-top:1rem;padding-top:0.75rem;border-top:1px solid var(--border,#e2e8f0)">
            <strong>${g.ground.name}</strong>
            <span class="badge-conf ${confCls}">${g.confidence} confidence</span>
            <span style="font-size:0.85rem;opacity:0.8">(${g.confidence_reason})</span>
            <div class="practice-strip">
              ${(g.hourly || []).slice(0, 24).map((h) => `<div class="practice-slot" style="background:${bandColor(h.q50)}" title="${h.time}: ${h.q50} (${h.q10}-${h.q90})">${Math.round(h.q50)}</div>`).join("")}
            </div>
            <div style="font-size:0.9rem">Best slot: <strong>${bw.start.slice(11, 16)}-${bw.end.slice(11, 16)}</strong> · ${bw.action} · ${bw.why}</div>
            ${bw.fog_warning ? `<div style="color:#b45309;font-size:0.85rem">⚠️ Fog warning: low visibility in early slots.</div>` : ""}
          </div>
        `;
      }
      resEl.innerHTML = html;
    } catch (err) {
      resEl.textContent = `Could not load practice plan: ${err.message}`;
    }
  }

  window.openPracticeView = function () {
    let view = document.getElementById("practice-view");
    if (!view) {
      view = document.createElement("section");
      view.id = "practice-view";
      document.body.appendChild(view);
    }
    view.hidden = false;
    loadPlan();
  };

  document.addEventListener("DOMContentLoaded", () => {
    const btn = document.getElementById("nav-practice-btn");
    if (btn) btn.addEventListener("click", window.openPracticeView);
  });
})();
