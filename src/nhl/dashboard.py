"""Build one dashboard per team: record and league ranks."""

from __future__ import annotations

from src.nhl.boards import LOGO_URL, five_on_five

# (key, label, what it measures, lower is better, decimals, suffix)
METRICS = [
    ("xgf60", "Chance creation", "5-on-5 expected goals for per 60", False, 2, ""),
    ("xga60", "Chance prevention", "5-on-5 expected goals against per 60", True, 2, ""),
    ("finishing60", "Finishing", "5-on-5 goals above expected per 60", False, 2, ""),
    ("goaltending60", "Goaltending", "5-on-5 goals saved above expected per 60", False, 2, ""),
    ("pp_pct", "Power play", "Power play success rate", False, 1, "%"),
    ("pk_pct", "Penalty kill", "Penalty kill success rate", False, 1, "%"),
    ("shorthanded", "Discipline", "Times shorthanded per game", True, 2, ""),
]


def league_ranks(values: dict[str, float], lower_is_better: bool) -> dict[str, int]:
    """1 is best. Tied teams share the better rank."""
    ordered = sorted(values.values(), reverse=not lower_is_better)
    return {team: ordered.index(value) + 1 for team, value in values.items()}


def _profiles(team_stats: dict[str, dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {team: [] for team in team_stats}
    for key, label, detail, lower, digits, suffix in METRICS:
        values = {team: s[key] for team, s in team_stats.items()}
        for team, rank in league_ranks(values, lower).items():
            out[team].append(
                {
                    "key": key,
                    "label": label,
                    "detail": detail,
                    "value": f"{values[team]:.{digits}f}{suffix}",
                    "rank": rank,
                }
            )
    return out


def build_dashboards(
    standings: list[dict],
    team_rows: list[dict],
    summary: list[dict],
    penalty_kill: list[dict],
) -> list[dict]:
    """One entry per team in the standings, sorted by name."""
    stats = five_on_five(team_rows)
    for r in summary:
        stats[r["team"]].update(
            pp_pct=100 * r["powerPlayPct"], pk_pct=100 * r["penaltyKillPct"]
        )
    for r in penalty_kill:
        stats[r["team"]]["shorthanded"] = r["timesShorthandedPerGame"]

    profiles = _profiles(stats)
    league_rank = league_ranks({s["team"]: s["pointPctg"] for s in standings}, False)

    teams = []
    for s in standings:
        team = s["team"]
        teams.append(
            {
                "team": team,
                "name": s["teamName"]["default"],
                "logo_url": LOGO_URL.format(team=team),
                "record": f"{s['wins']}-{s['losses']}-{s['otLosses']}",
                "points": s["points"],
                "point_pct": round(s["pointPctg"], 3),
                "league_rank": league_rank[team],
                "division": s["divisionName"],
                "division_rank": s["divisionSequence"],
                "goals_for": s["goalFor"],
                "goals_against": s["goalAgainst"],
                "last10": f"{s['l10Wins']}-{s['l10Losses']}-{s['l10OtLosses']}",
                "streak": f"{s.get('streakCode', '')}{s.get('streakCount', '')}",
                "profile": profiles[team],
            }
        )
    return sorted(teams, key=lambda t: t["name"])
