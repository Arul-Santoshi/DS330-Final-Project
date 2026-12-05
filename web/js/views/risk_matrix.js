import { risk_colors, matrix_ramp } from "../palettes.js";
import { show_tooltip, hide_tooltip } from "../tooltip.js";
import { draw_risk_legend } from "../legend.js";

const levels = [1, 2, 3, 4, 5];
const level_words = { 1: "fell most", 5: "grew most" };
const cell = 80;
const left = 130;
const top = 72;
const width = left + 5 * cell + 8;
const height = top + 5 * cell + 8;
const format_count = d3.format(",");
const format_share = d3.format(".1%");
const format_short = d3.format(".3~s");

// households use a square root scale because the diagonal cells are much bigger than the rest
const measures = {
  share: {
    title: "share of the row's moves",
    format: format_share,
    value: d => d.share_of_origin,
    scale: d3.scaleSequential,
    bar_scale: d3.scaleLinear,
  },
  households: {
    title: "households (tax returns)",
    format: format_short,
    value: d => d.households,
    scale: d3.scaleSequentialSqrt,
    bar_scale: d3.scaleSqrt,
  },
};

function x(level) {
  return left + (level - 1) * cell;
}

function y(level) {
  return top + (level - 1) * cell;
}

export function create_risk_matrix(section, data, bus) {
  const { matrix, meta } = data;
  const cells_by_year = d3.group(matrix, d => d.year_pair);
  let measure = "share";
  let last_state = null;

  section.select("#matrix-year-slider")
    .attr("max", meta.year_pairs.length - 1)
    .on("input", event => bus.call("set_year_pair", null, meta.year_pairs[+event.target.value]));
  section.selectAll("input[name=measure]").on("change", event => {
    measure = event.target.value;
    draw(last_state);
  });

  const chart = section.select(".chart");
  const svg = chart.append("svg")
    .attr("class", "matrix")
    .attr("viewBox", [0, 0, width, height]);

  svg.append("text")
    .attr("class", "axis-title")
    .attr("x", left + 2.5 * cell)
    .attr("y", 14)
    .text("Moved to a county at risk level");
  svg.append("text")
    .attr("class", "axis-title")
    .attr("transform", `translate(14, ${top + 2.5 * cell}) rotate(-90)`)
    .text("Moved from a county at risk level");

  for (const level of levels) {
    const column = svg.append("g").attr("transform", `translate(${x(level) + cell / 2}, 0)`);
    column.append("text").attr("class", "level-number").attr("y", 38).text(level);
    column.append("text").attr("class", "level-words").attr("y", 52).text(level_words[level] ?? "");
    svg.append("rect")
      .attr("x", x(level) + 1)
      .attr("y", top - 10)
      .attr("width", cell - 2)
      .attr("height", 6)
      .attr("fill", risk_colors[level]);

    const row = svg.append("g").attr("transform", `translate(${left - 40}, ${y(level) + cell / 2})`);
    row.append("text").attr("class", "level-number").attr("y", 4).text(level);
    row.append("text").attr("class", "level-words").attr("y", 18).text(level_words[level] ?? "");
    svg.append("rect")
      .attr("x", left - 10)
      .attr("y", y(level) + 1)
      .attr("width", 6)
      .attr("height", cell - 2)
      .attr("fill", risk_colors[level]);
  }

  const cells = svg.append("g").attr("class", "cells");
  const selected_box = svg.append("g").attr("class", "selected-cell");
  selected_box.append("rect").attr("class", "halo").attr("width", cell).attr("height", cell);
  selected_box.append("rect").attr("class", "line").attr("width", cell).attr("height", cell);

  const side = chart.append("div").attr("class", "legend");
  const caption = side.append("p").attr("class", "caption");
  const legend_title = side.append("p").attr("class", "legend-title");
  const color_bar = side.append("svg").attr("class", "color-bar").attr("width", 240).attr("height", 34);
  const gradient = color_bar.append("defs")
    .append("linearGradient")
    .attr("id", "matrix-gradient");
  gradient.selectAll("stop")
    .data(matrix_ramp)
    .join("stop")
    .attr("offset", (d, i) => i / (matrix_ramp.length - 1))
    .attr("stop-color", d => d);
  color_bar.append("rect")
    .attr("width", 200)
    .attr("height", 12)
    .attr("fill", "url(#matrix-gradient)");
  const bar_labels = color_bar.selectAll("text")
    .data([0, 0.5, 1])
    .join("text")
    .attr("x", d => d * 200)
    .attr("y", 28)
    .attr("text-anchor", d => ["start", "middle", "end"][d * 2]);
  draw_risk_legend(side, meta.risk_level_upper, "Risk levels: change in damage per person a year, 2025 dollars", false);

  function cell_html(d, rows) {
    const back = rows.find(r => r.origin_level === d.dest_level && r.dest_level === d.origin_level);
    const back_row = d.origin_level === d.dest_level ? "" : `
      <tr><td>Households the other way (level ${d.dest_level} to ${d.origin_level})</td><td>${format_count(back.households)}</td></tr>`;
    return `
      <strong>Moves from risk level ${d.origin_level} to level ${d.dest_level} counties, ${d.year_pair}</strong>
      <table>
        <tr><td>Households (tax returns)</td><td>${format_count(d.households)}</td></tr>
        <tr><td>Share of all moves out of level ${d.origin_level} counties</td><td>${format_share(d.share_of_origin)}</td></tr>
        ${back_row}
      </table>`;
  }

  function draw(state) {
    const rows = cells_by_year.get(state.year_pair);
    const { title, format, value, scale, bar_scale } = measures[measure];
    // one color scale over every year pair, so the slider shows real changes
    const largest = d3.max(matrix, value);
    const color = scale(d3.piecewise(d3.interpolateLab, matrix_ramp)).domain([0, largest]);

    const groups = cells.selectAll("g")
      .data(rows, d => `${d.origin_level}-${d.dest_level}`)
      .join(enter => {
        const g = enter.append("g");
        g.append("rect").attr("width", cell - 2).attr("height", cell - 2);
        g.append("text").attr("x", cell / 2 - 1).attr("y", cell / 2 + 4);
        return g;
      })
      .attr("transform", d => `translate(${x(d.dest_level) + 1}, ${y(d.origin_level) + 1})`)
      .on("mousemove", (event, d) => show_tooltip(event, cell_html(d, rows)))
      .on("mouseleave", hide_tooltip)
      .on("click", (event, d) => {
        const [from, to] = last_state.selected_levels ?? [];
        const same = from === d.origin_level && to === d.dest_level;
        bus.call("select_levels", null, same ? null : [d.origin_level, d.dest_level]);
      });
    groups.select("rect").attr("fill", d => color(value(d)));
    groups.select("text")
      .classed("on-dark", d => d3.lab(color(value(d))).l < 55)
      .text(d => format(value(d)));

    const [from, to] = state.selected_levels ?? [];
    selected_box.attr("display", from ? null : "none");
    if (from) selected_box.attr("transform", `translate(${x(to)}, ${y(from)})`);

    const total = d3.sum(rows, d => d.households);
    const up = d3.sum(rows.filter(d => d.dest_level > d.origin_level), d => d.households);
    const down = d3.sum(rows.filter(d => d.dest_level < d.origin_level), d => d.households);
    caption.text(`${state.year_pair}: ${format_count(total)} households moved between counties with a risk level. `
      + `${format_share(up / total)} moved to a higher level (right of the diagonal), ${format_share(down / total)} `
      + `to a lower one (left of it) and ${format_share((total - up - down) / total)} within the same level.`);

    legend_title.text(`Cell color and number: ${title} (same scale for every year pair)`);
    // value at each label's spot on the bar (the middle is not half the largest on a square root scale)
    const position = bar_scale().domain([0, largest]);
    bar_labels.text(d => d ? format(position.invert(d)) : "0");
  }

  return {
    update(state) {
      last_state = state;
      section.select("#matrix-year-slider").property("value", meta.year_pairs.indexOf(state.year_pair));
      section.select("#matrix-year-label").text(state.year_pair);
      section.select("#matrix-year-note").text(meta.year_pair_notes[state.year_pair] ?? "");
      draw(state);
    },
  };
}
