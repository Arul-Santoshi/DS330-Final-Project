import { create_bivariate_map } from "./views/bivariate_map.js";
import { create_flow_map } from "./views/flow_map.js";
import { create_risk_matrix } from "./views/risk_matrix.js";

const [topology, summary, meta, matrix] = await Promise.all([
  d3.json("data/counties-albers-10m.json"),
  d3.json("data/county_summary.json"),
  d3.json("data/meta.json"),
  d3.json("data/risk_matrix.json"),
]);

// selected_levels is [origin level, destination level] from a matrix cell
const state = { selected_fips: null, selected_levels: null, year_pair: meta.year_pairs.at(-1), direction: "out" };
const bus = d3.dispatch("select_county", "select_levels", "set_year_pair", "set_direction");
const data = { topology, summary, meta, matrix };

const views = [
  create_bivariate_map(d3.select("#bivariate-map .chart"), data, bus),
  create_flow_map(d3.select("#flow-map"), data, bus),
  create_risk_matrix(d3.select("#risk-matrix"), data, bus),
];

function update_views() {
  views.forEach(view => view.update(state));
}

bus.on("select_county", fips => {
  state.selected_fips = fips;
  update_views();
});
bus.on("select_levels", levels => {
  state.selected_levels = levels;
  update_views();
});
bus.on("set_year_pair", year_pair => {
  state.year_pair = year_pair;
  update_views();
});
bus.on("set_direction", direction => {
  state.direction = direction;
  update_views();
});

d3.select(window).on("keydown", event => {
  if (event.key === "Escape") {
    bus.call("select_county", null, null);
    bus.call("select_levels", null, null);
  }
});

d3.select("#sources")
  .selectAll("li")
  .data(meta.sources)
  .join("li")
  .append("a")
  .attr("href", d => d.url)
  .text(d => d.name);

update_views();
