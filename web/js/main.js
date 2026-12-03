import { create_bivariate_map } from "./views/bivariate_map.js";
import { create_flow_map } from "./views/flow_map.js";

const [topology, summary, meta] = await Promise.all([
  d3.json("data/counties-albers-10m.json"),
  d3.json("data/county_summary.json"),
  d3.json("data/meta.json"),
]);

const state = { selected_fips: null, year_pair: meta.year_pairs.at(-1), direction: "out" };
const bus = d3.dispatch("select_county", "set_year_pair", "set_direction");
const data = { topology, summary, meta };

const views = [
  create_bivariate_map(d3.select("#bivariate-map .chart"), data, bus),
  create_flow_map(d3.select("#flow-map"), data, bus),
];

function update_views() {
  views.forEach(view => view.update(state));
}

bus.on("select_county", fips => {
  state.selected_fips = fips;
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
  if (event.key === "Escape") bus.call("select_county", null, null);
});

d3.select("#sources")
  .selectAll("li")
  .data(meta.sources)
  .join("li")
  .append("a")
  .attr("href", d => d.url)
  .text(d => d.name);

update_views();
