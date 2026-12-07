import { mountNhlCharts } from "./nhl-charts.js?v=3";

const fixed = (digits) => (v) => Number(v).toFixed(digits);

function teamOpts({ xKey, yKey, xLabel, yLabel, digits, quadrants, lowerYIsBetter = false }) {
  const format = fixed(digits);
  return {
    xKey,
    yKey,
    xLabel,
    yLabel,
    xFormat: format,
    yFormat: format,
    labelKey: "team",
    padLeft: 58,
    pointHref: (t) => `teams.html?team=${encodeURIComponent(t.team)}`,
    nameHeader: "Team",
    yReverse: lowerYIsBetter,
    ySign: lowerYIsBetter ? -1 : 1,
    guideXLabel: "Median",
    guideYLabel: "Median",
    quadrantLabels: quadrants,
    tooltip: (t) => `${t.team} · ${xLabel} ${format(t[xKey])} · ${yLabel} ${format(t[yKey])}`,
  };
}

const VIEWS = {
  play: {
    label: "Play",
    title: "Team Play · 5-on-5",
    note: "Expected goals per 60 minutes. The Y axis is flipped, so up and right is better. Click a logo for the team page.",
    chartOpts: teamOpts({
      xKey: "xgf60",
      yKey: "xga60",
      xLabel: "xG For Per 60",
      yLabel: "xG Against Per 60",
      digits: 2,
      lowerYIsBetter: true,
      quadrants: {
        topLeft: "Low event",
        topRight: "Good",
        bottomLeft: "Poor",
        bottomRight: "High event",
      },
    }),
  },
  results: {
    label: "Finishing & goaltending",
    title: "Finishing and Goaltending · 5-on-5",
    note: "Goals scored above expected, and goals saved above expected, per 60 minutes. Both mix skill and luck.",
    chartOpts: teamOpts({
      xKey: "finishing60",
      yKey: "goaltending60",
      xLabel: "Finishing Per 60",
      yLabel: "Goaltending Per 60",
      digits: 2,
      quadrants: {
        topLeft: "Goaltending ahead",
        topRight: "Both ahead",
        bottomLeft: "Both behind",
        bottomRight: "Finishing ahead",
      },
    }),
  },
  special: {
    label: "Special teams",
    title: "Special Teams",
    note: "Power play and penalty kill success rates.",
    chartOpts: teamOpts({
      xKey: "pp_pct",
      yKey: "pk_pct",
      xLabel: "Power Play %",
      yLabel: "Penalty Kill %",
      digits: 1,
      quadrants: {
        topLeft: "Strong PK",
        topRight: "Strong both",
        bottomLeft: "Weak both",
        bottomRight: "Strong PP",
      },
    }),
  },
};

export function mountNhlOverviewPage() {
  return mountNhlCharts(
    "nhl-overview",
    "nhl/overview.json",
    [Object.entries(VIEWS).map(([id, v]) => ({ id, label: v.label }))],
    ([id]) => ({ board: id, ...VIEWS[id] })
  );
}
