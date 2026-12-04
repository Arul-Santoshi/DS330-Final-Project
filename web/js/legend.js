import { risk_colors, no_data_color } from "./palettes.js";

const format_change = d3.format("+$,.2f");

// each risk level as its range of change in damage per person a year
export function risk_level_labels(risk_upper) {
  return {
    1: `${format_change(risk_upper[0])} or less`,
    2: `${format_change(risk_upper[0])} to ${format_change(risk_upper[1])}`,
    3: `${format_change(risk_upper[1])} to ${format_change(risk_upper[2])}`,
    4: `${format_change(risk_upper[2])} to ${format_change(risk_upper[3])}`,
    5: `above ${format_change(risk_upper[3])}`,
  };
}

export function draw_risk_legend(container, risk_upper, title, show_alaska) {
  const labels = risk_level_labels(risk_upper);
  container.append("p").attr("class", "legend-title").text(title);
  const rows = container.append("div").attr("class", "risk-legend");
  for (const level of [1, 2, 3, 4, 5]) {
    const row = rows.append("div").attr("class", "risk-row");
    row.append("span").attr("class", "risk-swatch").style("background", risk_colors[level]);
    row.append("span").text(`${level}: ${labels[level]}`);
  }
  if (show_alaska) {
    const none = rows.append("div").attr("class", "risk-row");
    none.append("span").attr("class", "risk-swatch no-level").style("border-color", no_data_color);
    none.append("span").text("No level (Alaska)");
  }
}
