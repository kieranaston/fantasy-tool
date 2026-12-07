/** NHL chart pages: toggle buttons above a shared scatter board. */

import { fetchJSON, formatUpdated } from "./config.js?v=17";
import { mountStreamerBoard } from "./streamer-chart.js?v=17";
import { escapeHtml } from "./shared.js?v=2";

/**
 * @param {string} rootId
 * @param {string} file JSON under docs/data/
 * @param {Array<Array<{id:string,label:string}>>} toggles one button group per choice
 * @param {(ids:string[]) => {board:string,title:string,note:string,chartOpts:object}} view
 */
export async function mountNhlCharts(rootId, file, toggles, view) {
  const root = document.getElementById(rootId);
  if (!root) return;
  const data = await fetchJSON(file);

  root.innerHTML = `<div class="chart-toggles">${toggles
    .map(
      (group, g) =>
        `<div class="chart-toggle-group">${group
          .map(
            (t) =>
              `<button type="button" class="def-quad-filter" data-group="${g}" data-id="${escapeHtml(t.id)}">${escapeHtml(t.label)}</button>`
          )
          .join("")}</div>`
    )
    .join("")}</div><div class="chart-board"></div>`;

  const selected = toggles.map((group) => group[0].id);
  const bar = root.querySelector(".chart-toggles");

  const render = () => {
    for (const btn of bar.querySelectorAll("button")) {
      const on = selected[btn.dataset.group] === btn.dataset.id;
      btn.classList.toggle("is-active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    }
    const { board, title, note, chartOpts } = view(selected);
    // A fresh element each time, so the previous chart's listeners are dropped.
    const target = document.createElement("div");
    target.className = "chart-board";
    root.querySelector(".chart-board").replaceWith(target);
    mountStreamerBoard(target, {
      title: `${data.season} ${title}`,
      data: { ...data.boards[board], note, last_updated: data.last_updated },
      formatUpdated,
      ariaLabel: `${title} scatter chart`,
      emptyMessage: "No data for this chart.",
      chartOpts,
    });
  };

  bar.addEventListener("click", (e) => {
    const btn = e.target.closest("button");
    if (!btn) return;
    selected[btn.dataset.group] = btn.dataset.id;
    render();
  });
  render();
}
