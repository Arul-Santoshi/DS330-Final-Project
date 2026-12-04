import { bivariate_colors, no_data_color } from "../palettes.js";
import { show_tooltip, hide_tooltip } from "../tooltip.js";
import { risk_level_labels } from "../legend.js";

const width = 975;
const height = 610;
const format_money = d3.format("$,.2f");
const format_change = d3.format("+$,.2f");
const format_rate = d3.format("+.1f");

export function create_bivariate_map(container, data, bus) {
  const { topology, summary, meta } = data;
  const counties = topojson.feature(topology, topology.objects.counties).features;
  const state_borders = topojson.mesh(topology, topology.objects.states, (a, b) => a !== b);
  const path = d3.geoPath();

  const svg = container.append("svg")
    .attr("class", "map")
    .attr("viewBox", [0, 0, width, height]);
  const layer = svg.append("g");

  const county_paths = layer.append("g")
    .attr("class", "counties")
    .selectAll("path")
    .data(counties)
    .join("path")
    .attr("d", path)
    .attr("fill", d => bivariate_colors[summary[d.id].bivariate_class] ?? no_data_color);

  layer.append("path")
    .datum(state_borders)
    .attr("class", "state-borders")
    .attr("d", path);
  const level_outlines = ["from", "to"].map(kind => {
    const g = layer.append("g").attr("class", `level-outline ${kind}`);
    g.append("path").attr("class", "halo");
    g.append("path").attr("class", "line");
    return g;
  });
  const hover_outline = layer.append("path").attr("class", "hover-outline");
  const selected_halo = layer.append("path").attr("class", "selected-halo");
  const selected_outline = layer.append("path").attr("class", "selected-outline");

  county_paths
    .on("mouseenter", (event, d) => hover_outline.attr("d", path(d)))
    .on("mousemove", (event, d) => show_tooltip(event, tooltip_html(summary[d.id])))
    .on("mouseleave", () => {
      hover_outline.attr("d", null);
      hide_tooltip();
    })
    .on("click", (event, d) => bus.call("select_county", null, d.id));

  const zoom = d3.zoom()
    .scaleExtent([1, 8])
    .translateExtent([[0, 0], [width, height]])
    .clickDistance(4)
    .on("zoom", event => layer.attr("transform", event.transform));
  svg.call(zoom);

  const legend = draw_legend(container, meta.damage_third_upper);
  const level_key = legend.append("div").attr("class", "level-key");
  const level_labels = risk_level_labels(meta.risk_level_upper);
  legend.append("button")
    .text("Reset zoom")
    .on("click", () => svg.transition().call(zoom.transform, d3.zoomIdentity));

  // outer border of all counties at one risk level, kept once drawn
  const level_borders = new Map();
  function level_border(level) {
    if (!level_borders.has(level)) {
      const inside = d => summary[d.id].risk_level === level;
      const border = topojson.mesh(topology, topology.objects.counties, (a, b) => inside(a) !== inside(b) || (a === b && inside(a)));
      level_borders.set(level, path(border));
    }
    return level_borders.get(level);
  }

  return {
    update(state) {
      const selected = counties.find(d => d.id === state.selected_fips);
      const outline = selected ? path(selected) : null;
      selected_halo.attr("d", outline);
      selected_outline.attr("d", outline);

      const [from, to] = state.selected_levels ?? [];
      // counties outside the two levels fade so the level counties keep their colors and stand out
      county_paths.classed("dimmed", d => from && summary[d.id].risk_level !== from && summary[d.id].risk_level !== to);
      level_outlines[0].selectAll("path").attr("d", from ? level_border(from) : null);
      level_outlines[1].selectAll("path").attr("d", from && to !== from ? level_border(to) : null);
      draw_level_key(level_key, level_labels, from, to);
    },
  };
}

function draw_level_key(key, labels, from, to) {
  key.selectAll("*").remove();
  if (!from) return;
  key.append("p").attr("class", "legend-title").text("Shown from the matrix, other counties faded (Esc clears)");
  const add_row = (kind, text) => {
    const row = key.append("p");
    row.append("span").attr("class", `line-sample ${kind}`);
    row.append("span").text(text);
  };
  if (from === to) {
    add_row("from", `Risk level ${from}: ${labels[from]}`);
  } else {
    add_row("from", `Moved from risk level ${from}: ${labels[from]}`);
    add_row("to", `Moved to risk level ${to}: ${labels[to]}`);
  }
}

function show_value(value, format) {
  return value === null ? "no data" : format(value);
}

function tooltip_html(county) {
  return `
    <strong>${county.name}, ${county.state_abbr}</strong>
    <table>
      <tr><td>Damage per person a year, 1996-2005</td><td>${show_value(county.damage_pc_early, format_money)}</td></tr>
      <tr><td>Damage per person a year, 2016-2025</td><td>${show_value(county.damage_pc_late, format_money)}</td></tr>
      <tr><td>Change (2025 dollars)</td><td>${show_value(county.damage_change, format_change)}</td></tr>
      <tr><td>Risk level (5 = damage grew most)</td><td>${county.risk_level ?? "no data"}</td></tr>
      <tr><td>Net migration per 1,000 residents a year (2011-12 to 2023-24 average)</td><td>${show_value(county.net_rate_per_1k_mean, format_rate)}</td></tr>
    </table>`;
}

function draw_legend(container, damage_upper) {
  const rows = [
    ["3", `above ${format_change(damage_upper[1])}`],
    ["2", `${format_change(damage_upper[0])} to ${format_change(damage_upper[1])}`],
    ["1", `${format_change(damage_upper[0])} or less`],
  ];

  const legend = container.append("div").attr("class", "legend");
  legend.append("p")
    .attr("class", "legend-title")
    .text("Change in storm damage per person a year (2025 dollars)");

  const grid = legend.append("div").attr("class", "legend-grid");
  grid.append("span");
  grid.append("span").attr("class", "column-title").text("Net migration, 2011-12 to 2023-24 average");
  grid.append("span");
  grid.append("span").attr("class", "column-label").text("Losing people");
  grid.append("span").attr("class", "column-label").text("Gaining people");
  for (const [third, label] of rows) {
    grid.append("span").attr("class", "row-label").text(label);
    grid.append("span").attr("class", "swatch").style("background", bivariate_colors[`${third}-1`]);
    grid.append("span").attr("class", "swatch").style("background", bivariate_colors[`${third}-2`]);
  }

  const no_data = legend.append("p").attr("class", "no-data");
  no_data.append("span").attr("class", "swatch").style("background", no_data_color);
  no_data.append("span").text("No data");
  return legend;
}
