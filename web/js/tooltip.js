const tooltip = d3.select("#tooltip");

export function show_tooltip(event, html) {
  tooltip.html(html).attr("hidden", null);
  const width = tooltip.node().offsetWidth;
  const height = tooltip.node().offsetHeight;
  const too_far_right = event.clientX + width + 30 > window.innerWidth;
  const too_low = event.clientY + height + 30 > window.innerHeight;
  tooltip
    .style("left", `${too_far_right ? event.pageX - width - 14 : event.pageX + 14}px`)
    .style("top", `${too_low ? event.pageY - height - 14 : event.pageY + 14}px`);
}

export function hide_tooltip() {
  tooltip.attr("hidden", "");
}
