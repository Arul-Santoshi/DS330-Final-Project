import { create_bivariate_map } from "./views/bivariate_map.js";

const [topology, summary, meta] = await Promise.all([
  d3.json("data/counties-albers-10m.json"),
  d3.json("data/county_summary.json"),
  d3.json("data/meta.json"),
]);

const state = { selected_fips: null };
const bus = d3.dispatch("select_county");

const map = create_bivariate_map(d3.select("#bivariate-map .chart"), { topology, summary, meta }, bus);

bus.on("select_county", fips => {
  state.selected_fips = fips;
  map.update(state);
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
