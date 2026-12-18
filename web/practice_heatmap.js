/* 14-day x 24h Smog Pattern Heatmap using bundled D3 */
window.renderPracticeHeatmap = function (containerId, days) {
  const el = document.getElementById(containerId);
  if (!el || typeof d3 === "undefined") return;
  el.innerHTML = "";
  if (!days || !days.length) {
    el.textContent = "No 14-day history yet for this ground.";
    return;
  }
  const w = 480, h = 140;
  const svg = d3.select(el).append("svg").attr("viewBox", `0 0 ${w} ${h}`).style("width", "100%");
  const cw = w / 24, ch = h / Math.max(1, days.length);
  const color = d3.scaleThreshold().domain([30, 60, 90, 120, 250]).range(["#22c55e", "#84cc16", "#eab308", "#f97316", "#ef4444", "#991b1b"]);
  days.forEach((d, r) => {
    (d.hourly || []).slice(0, 24).forEach((hr, c) => {
      svg.append("rect")
        .attr("x", c * cw).attr("y", r * ch)
        .attr("width", cw - 1).attr("height", ch - 1)
        .attr("fill", color(hr.q50 || 0));
    });
  });
};
