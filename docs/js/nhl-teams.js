/** NHL team dashboard: record, league ranks and strengths. */

import { fetchJSON, formatUpdated } from "./config.js?v=17";
import { escapeHtml } from "./shared.js?v=2";

const STRONG_RANK = 10; // top 10 is a strength
const WEAK_RANK = 23; // bottom 10 of 32 is a need

const tier = (rank) => (rank <= STRONG_RANK ? "strong" : rank >= WEAK_RANK ? "weak" : "mid");

function ordinal(n) {
  const suffix = n % 100 >= 11 && n % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] || "th";
  return `${n}${suffix}`;
}

function tile(label, value, sub = "") {
  return `<div class="team-tile">
    <div class="team-tile-label">${escapeHtml(label)}</div>
    <div class="team-tile-value">${escapeHtml(value)}</div>
    <div class="team-tile-sub">${escapeHtml(sub)}</div>
  </div>`;
}

function summaryHtml(t) {
  const diff = t.goals_for - t.goals_against;
  return `<div class="team-tiles">
    ${tile("Record", t.record, "W-L-OT")}
    ${tile("Points", t.points, `${t.point_pct.toFixed(3)} points %`)}
    ${tile("League rank", ordinal(t.league_rank), "by points %")}
    ${tile("Division", ordinal(t.division_rank), t.division)}
    ${tile("Goal difference", diff > 0 ? `+${diff}` : diff, `${t.goals_for} for, ${t.goals_against} against`)}
    ${tile("Last 10", t.last10, t.streak ? `Streak: ${t.streak}` : "")}
  </div>`;
}

function profileHtml(profile, teamCount) {
  return profile
    .map((m) => {
      const width = (100 * (teamCount - m.rank + 1)) / teamCount;
      return `<li class="team-metric team-metric--${tier(m.rank)}">
        <div class="team-metric-name">${escapeHtml(m.label)}<span>${escapeHtml(m.detail)}</span></div>
        <div class="team-metric-value">${escapeHtml(m.value)}</div>
        <div class="team-metric-bar" aria-hidden="true"><i style="width:${width}%"></i></div>
        <div class="team-metric-rank">${ordinal(m.rank)}</div>
      </li>`;
    })
    .join("");
}

function listHtml(title, metrics, empty) {
  const items = metrics.length
    ? `<ul>${metrics
        .map((m) => `<li><b>${escapeHtml(m.label)}</b> ${ordinal(m.rank)}</li>`)
        .join("")}</ul>`
    : `<p>${escapeHtml(empty)}</p>`;
  return `<div class="team-callout"><h3>${escapeHtml(title)}</h3>${items}</div>`;
}

export async function mountNhlTeamsPage() {
  const root = document.getElementById("nhl-teams");
  if (!root) return;
  const data = await fetchJSON("nhl/teams.json");
  const { teams } = data;

  const wanted = new URLSearchParams(location.search).get("team")?.toUpperCase();
  let team = teams.find((t) => t.team === wanted) || teams[0];

  root.innerHTML = `
    <div class="team-picker">
      <label for="team-select">Team</label>
      <select id="team-select">${teams
        .map((t) => `<option value="${escapeHtml(t.team)}">${escapeHtml(t.name)}</option>`)
        .join("")}</select>
      <span class="def-updated">${escapeHtml(data.season)} · ${escapeHtml(formatUpdated(data.last_updated))}</span>
    </div>
    <div class="team-body"></div>
  `;
  const select = root.querySelector("#team-select");
  const body = root.querySelector(".team-body");

  const render = () => {
    select.value = team.team;
    document.title = `${team.name} · NHL`;
    const ranked = [...team.profile].sort((a, b) => a.rank - b.rank);
    body.innerHTML = `
      <div class="team-head">
        <img src="${escapeHtml(team.logo_url)}" alt="" width="64" height="64" />
        <h1 class="def-title">${escapeHtml(team.name)}</h1>
      </div>
      ${summaryHtml(team)}
      <div class="team-columns">
        <section>
          <h2>League ranks</h2>
          <ul class="team-profile">${profileHtml(team.profile, teams.length)}</ul>
        </section>
        <section>
          <h2>Strengths and needs</h2>
          ${listHtml("Strengths", ranked.filter((m) => tier(m.rank) === "strong"), "No top 10 areas.")}
          ${listHtml("Needs", ranked.filter((m) => tier(m.rank) === "weak").reverse(), "No bottom 10 areas.")}
          <p class="team-note">Strengths rank in the top 10, needs in the bottom 10. Based on results so far; injuries, contracts and prospects aren't considered.</p>
        </section>
      </div>
    `;
  };

  select.addEventListener("change", () => {
    team = teams.find((t) => t.team === select.value) || team;
    const url = new URL(location.href);
    url.searchParams.set("team", team.team);
    history.replaceState(null, "", url);
    render();
  });
  render();
}
