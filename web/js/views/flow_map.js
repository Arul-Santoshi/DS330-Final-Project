import { risk_colors, no_data_color } from "../palettes.js";
import { show_tooltip, hide_tooltip } from "../tooltip.js";

const width = 975;
const height = 610;
const format_count = d3.format(",");
const format_change = d3.format("+$,.2f");

export function create_flow_map(section, data, bus) {
  const { topology, summary, meta } = data;
  const counties = topojson.feature(topology, topology.objects.counties).features;
  const path = d3.geoPath();
  const shapes = new Map(counties.map(d => [d.id, d]));
  const centroids = new Map(counties.map(d => [d.id, path.centroid(d)]));
  const flow_files = new Map();
  let zoom_scale = 1;

  section.select("#year-slider")
    .attr("max", meta.year_pairs.length - 1)
    .on("input", event => bus.call("set_year_pair", null, meta.year_pairs[+event.target.value]));
  section.selectAll("input[name=direction]")
    .on("change", event => bus.call("set_direction", null, event.target.value));
  section.selectAll(".examples button").on("click", event => {
    bus.call("set_year_pair", null, event.target.dataset.year);
    bus.call("select_county", null, event.target.dataset.fips);
  });

  const chart = section.select(".chart");
  const svg = chart.append("svg")
    .attr("class", "map")
    .attr("viewBox", [0, 0, width, height]);
  const layer = svg.append("g");
  layer.append("path")
    .datum(topojson.feature(topology, topology.objects.nation))
    .attr("class", "nation")
    .attr("d", path);
  layer.append("path")
    .datum(topojson.mesh(topology, topology.objects.states, (a, b) => a !== b))
    .attr("class", "light-state-borders")
    .attr("d", path);
  const home_outline = layer.append("path").attr("class", "home-outline");
  const arcs = layer.append("g").attr("class", "arcs");
  const dots = layer.append("g").attr("class", "dots");
  const message = svg.append("text")
    .attr("class", "map-message")
    .attr("x", width / 2)
    .attr("y", height / 2);

  const zoom = d3.zoom()
    .scaleExtent([1, 8])
    .translateExtent([[0, 0], [width, height]])
    .clickDistance(4)
    .on("zoom", event => {
      layer.attr("transform", event.transform);
      zoom_scale = event.transform.k;
      dots.selectAll("circle").attr("r", d => d.radius / zoom_scale);
    });
  svg.call(zoom);

  const side = chart.append("div").attr("class", "legend");
  const caption = side.append("div").attr("class", "caption");
  side.append("p").attr("class", "legend-title").text("Line width: households (tax returns)");
  const width_legend = side.append("svg").attr("class", "width-legend").attr("width", 240).attr("height", 76);
  draw_risk_legend(side, meta.risk_level_upper);
  side.append("button")
    .text("Reset zoom")
    .on("click", () => svg.transition().call(zoom.transform, d3.zoomIdentity));

  function risk_color(fips) {
    return risk_colors[summary[fips].risk_level] ?? no_data_color;
  }

  function link_html(state, link) {
    const home = summary[state.selected_fips];
    const partner = summary[link.partner];
    const from = state.direction === "out" ? home : partner;
    const to = state.direction === "out" ? partner : home;
    return `
      <strong>${from.name}, ${from.state_abbr} to ${to.name}, ${to.state_abbr}</strong>
      <table>
        <tr><td>Households (tax returns), ${state.year_pair}</td><td>${format_count(link.households)}</td></tr>
        <tr><td>Risk level of ${partner.name} (1 to 5)</td><td>${partner.risk_level ?? "no data"}</td></tr>
        <tr><td>Its damage change per person a year</td><td>${partner.damage_change === null ? "no data" : format_change(partner.damage_change)}</td></tr>
      </table>`;
  }

  function draw(state, rows, largest) {
    const fips = state.selected_fips;
    const links = rows.map(([partner, households]) => ({ partner, households }));
    const home = centroids.get(fips);
    const scale = d3.scaleSqrt().domain([0, largest ?? 1]).range([0, 12]);

    hide_tooltip();
    home_outline.attr("d", fips ? path(shapes.get(fips)) : null);

    arcs.selectAll("path")
      .data(links, d => d.partner)
      .join("path")
      .attr("d", d => {
        const partner = centroids.get(d.partner);
        return state.direction === "out" ? arc_path(home, partner) : arc_path(partner, home);
      })
      .attr("stroke", d => risk_color(d.partner))
      .attr("stroke-width", d => Math.max(1, scale(d.households)))
      .classed("no-level", d => summary[d.partner].risk_level === null)
      .on("mousemove", (event, d) => show_tooltip(event, link_html(state, d)))
      .on("mouseleave", hide_tooltip);

    const points = links.map(d => ({ fips: d.partner, radius: 3.5, link: d }));
    if (fips) points.push({ fips, radius: 6 });
    dots.selectAll("circle")
      .data(points, d => d.fips)
      .join("circle")
      .attr("cx", d => centroids.get(d.fips)[0])
      .attr("cy", d => centroids.get(d.fips)[1])
      .attr("r", d => d.radius / zoom_scale)
      .attr("fill", d => risk_color(d.fips))
      .classed("home", d => !d.link)
      .on("mousemove", (event, d) => {
        const county = summary[d.fips];
        show_tooltip(event, d.link ? link_html(state, d.link) : `<strong>${county.name}, ${county.state_abbr}</strong>`);
      })
      .on("mouseleave", hide_tooltip)
      .on("click", (event, d) => bus.call("select_county", null, d.fips));

    if (!fips) {
      message.text("Click a county on the map above, or pick a disaster.");
    } else if (fips.startsWith("09") && state.year_pair >= "2021-22") {
      message.text("No IRS data for Connecticut counties from 2021-22 on.");
    } else if (!links.length) {
      message.text(`No moves of 20 or more households in ${state.year_pair}.`);
    } else {
      message.text("");
    }

    caption.selectAll("*").remove();
    if (fips) {
      const county = summary[fips];
      const total = d3.sum(links, d => d.households);
      caption.append("strong").text(`${county.name}, ${county.state_abbr}`);
      caption.append("div").text(`Risk level ${county.risk_level ?? "no data"}`);
      const counted = state.direction === "out" ? "moved to its top" : "moved in from its top";
      caption.append("div").text(`${state.year_pair}: ${format_count(total)} households ${counted} ${links.length} counties`);
    }

    draw_width_legend(width_legend, scale, links);
  }

  return {
    update(state) {
      section.select("#year-slider").property("value", meta.year_pairs.indexOf(state.year_pair));
      section.select("#year-label").text(state.year_pair);
      section.selectAll("input[name=direction]").property("checked", function () {
        return this.value === state.direction;
      });

      const fips = state.selected_fips;
      if (!fips) {
        draw(state, []);
        return;
      }
      if (!flow_files.has(fips)) flow_files.set(fips, d3.json(`data/flows/${fips}.json`));
      flow_files.get(fips)
        .then(file => {
          if (file.fips !== state.selected_fips) return;
          // one width scale per county, so the slider and the in/out toggle show real changes
          const all_moves = Object.values(file.year_pairs).flatMap(pair => [...pair.out, ...pair.in]);
          draw(state, file.year_pairs[state.year_pair][state.direction], d3.max(all_moves, d => d[1]));
        })
        .catch(() => {
          flow_files.delete(fips);
          if (fips !== state.selected_fips) return;
          draw(state, []);
          message.text("Could not load moves for this county.");
        });
    },
  };
}

// bow every arc to the same side of its direction of travel
function arc_path(from, to) {
  const [x0, y0] = from;
  const [x1, y1] = to;
  const bend = 0.2;
  const cx = (x0 + x1) / 2 - (y1 - y0) * bend;
  const cy = (y0 + y1) / 2 + (x1 - x0) * bend;
  return `M${x0},${y0}Q${cx},${cy} ${x1},${y1}`;
}

function draw_width_legend(svg, scale, links) {
  svg.selectAll("*").remove();
  if (!links.length) return;
  const values = [...new Set([links[0].households, links[Math.floor(links.length / 2)].households, links.at(-1).households])];
  values.forEach((value, i) => {
    const y = 12 + i * 24;
    svg.append("line")
      .attr("class", "width-sample")
      .attr("x1", 0)
      .attr("x2", 48)
      .attr("y1", y)
      .attr("y2", y)
      .attr("stroke-width", Math.max(1, scale(value)));
    svg.append("text")
      .attr("x", 60)
      .attr("y", y + 4)
      .text(format_count(value));
  });
}

function draw_risk_legend(side, risk_upper) {
  side.append("p")
    .attr("class", "legend-title")
    .text("Color: the other county's risk level (change in damage per person a year, 2025 dollars)");
  const labels = [
    `${format_change(risk_upper[0])} or less`,
    `${format_change(risk_upper[0])} to ${format_change(risk_upper[1])}`,
    `${format_change(risk_upper[1])} to ${format_change(risk_upper[2])}`,
    `${format_change(risk_upper[2])} to ${format_change(risk_upper[3])}`,
    `above ${format_change(risk_upper[3])}`,
  ];
  const rows = side.append("div").attr("class", "risk-legend");
  labels.forEach((label, i) => {
    const row = rows.append("div").attr("class", "risk-row");
    row.append("span").attr("class", "risk-swatch").style("background", risk_colors[i + 1]);
    row.append("span").text(`${i + 1}: ${label}`);
  });
  const none = rows.append("div").attr("class", "risk-row");
  none.append("span").attr("class", "risk-swatch no-level").style("border-color", no_data_color);
  none.append("span").text("No level (Alaska)");
}
