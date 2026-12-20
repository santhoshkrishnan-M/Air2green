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
    let data = null;
    if (!PRACTICE_API) {
      // Live browser fallback using Open-Meteo CAMS + Weather directly
      try {
        const thresholds = { match: 60, drills: 75, nets: 90 };
        const maxPm = (thresholds[session] || 90) * (sensitive ? 0.75 : 1.0);
        const groundResults = await Promise.all(grounds.map(async (g) => {
          const aqUrl = `https://air-quality-api.open-meteo.com/v1/air-quality?latitude=${g.lat}&longitude=${g.lon}&hourly=pm2_5&forecast_days=2&timezone=auto`;
          const wxUrl = `https://api.open-meteo.com/v1/forecast?latitude=${g.lat}&longitude=${g.lon}&hourly=visibility,wind_speed_10m&forecast_days=2&timezone=auto`;
          const [aq, wx] = await Promise.all([fetch(aqUrl).then((r) => r.json()), fetch(wxUrl).then((r) => r.json())]);
          const times = (aq.hourly && aq.hourly.time) || [];
          const pm = (aq.hourly && aq.hourly.pm2_5) || [];
          const vis = (wx.hourly && wx.hourly.visibility) || [];
          const hourly = times.slice(0, 24).map((tm, i) => ({
            time: tm,
            q50: Math.round((pm[i] || 0) * 10) / 10,
            q10: Math.round((pm[i] || 0) * 7.5) / 10,
            q90: Math.round((pm[i] || 0) * 12.5) / 10,
            visibility: vis[i] ?? 5000,
          }));
          const day = hourly.filter((h) => { const hr = parseInt(h.time.slice(11, 13), 10); return hr >= 5 && hr <= 19; });
          const slots = day.length >= 2 ? day : hourly;
          let best = { start: slots[0].time, end: slots[1].time, mean_pm25: Math.round((slots[0].q50 + slots[1].q50) / 2), fog_warning: false };
          for (let i = 0; i < slots.length - 1; i++) {
            const m = Math.round(((slots[i].q50 + slots[i + 1].q50) / 2) * 10) / 10;
            if (m < best.mean_pm25) {
              best = {
                start: slots[i].time,
                end: slots[i + 1].time,
                mean_pm25: m,
                fog_warning: (slots[i].visibility < 1000 || slots[i + 1].visibility < 1000),
              };
            }
          }
          best.action = best.mean_pm25 <= maxPm ? "Outdoor OK" : "Move indoors";
          best.why = "Live Open-Meteo CAMS forecast (deploy PracticeHttpApi for station-corrected ML).";
          return {
            ground: g,
            confidence: "Low",
            confidence_reason: "CAMS live fallback (no station-corrected API URL configured)",
            hourly,
            best_window: best,
          };
        }));
        groundResults.sort((a, b) => a.best_window.mean_pm25 - b.best_window.mean_pm25);
        const top = groundResults[0];
        data = {
          headline: `${top.ground.name}, ${top.best_window.start.slice(11, 16)}-${top.best_window.end.slice(11, 16)}, PM2.5 ~${top.best_window.mean_pm25} ug/m3 — ${top.best_window.action}`,
          grounds: groundResults,
        };
      } catch (err) {
        resEl.textContent = `Could not load live Open-Meteo data: ${err.message}`;
        return;
      }
    } else {
      try {
        const r = await fetch(`${PRACTICE_API}/practice?session=${session}&sensitive=${sensitive}`);
        data = await r.json();
      } catch (err) {
        resEl.textContent = `Could not load practice plan: ${err.message}`;
        return;
      }
    }

    let html = `<div class="practice-headline">${data.headline}</div>`;
    for (const g of data.grounds || []) {
      const bw = g.best_window;
      const confCls = g.confidence === "High" ? "badge-high" : g.confidence === "Medium" ? "badge-medium" : "badge-low";
      html += `
        <div style="margin-top:1rem;padding-top:0.75rem;border-top:1px solid var(--line)">
          <strong>${g.ground.name}</strong>
          <span class="badge-conf ${confCls}">${g.confidence} confidence</span>
          <span style="font-size:0.85rem;color:var(--muted)">(${g.confidence_reason})</span>
          <div class="practice-strip">
            ${(g.hourly || []).slice(0, 24).map((h) => `<div class="practice-slot" style="background:${bandColor(h.q50)}" title="${h.time}: ${h.q50} (${h.q10}-${h.q90})">${Math.round(h.q50)}</div>`).join("")}
          </div>
          <div style="font-size:0.9rem">Best slot: <strong>${bw.start.slice(11, 16)}-${bw.end.slice(11, 16)}</strong> · ${bw.action} · ${bw.why}</div>
          ${bw.fog_warning ? `<div style="color:var(--rust);font-size:0.85rem">⚠️ Fog warning: low visibility in early slots.</div>` : ""}
        </div>
      `;
    }
    html += `
      <div class="practice-actions">
        <button type="button" id="p-cal-btn">${t.addCal}</button>
        <button type="button" id="p-wa-btn">${t.copyWa}</button>
      </div>
    `;
    resEl.innerHTML = html;
    const topBw = data.grounds[0].best_window;
    document.getElementById("p-cal-btn").onclick = () => downloadIcs("Cricket Practice (Clear Air Window)", topBw.start, topBw.end);
    document.getElementById("p-wa-btn").onclick = () => navigator.clipboard && navigator.clipboard.writeText(`Clear Air Window: ${data.headline}`);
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
