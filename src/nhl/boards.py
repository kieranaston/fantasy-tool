"""Build the league overview charts."""

from __future__ import annotations

from statistics import median

LOGO_URL = "https://assets.nhle.com/logos/nhl/svg/{team}_light.svg"


def five_on_five(rows: list[dict]) -> dict[str, dict[str, float]]:
    """Per-team 5-on-5 rates from MoneyPuck team rows, keyed by team code."""
    out = {}
    for r in rows:
        if r["situation"] != "5on5":
            continue
        per60 = 3600 / float(r["iceTime"])
        xgf, xga = float(r["xGoalsFor"]), float(r["xGoalsAgainst"])
        gf, ga = float(r["goalsFor"]), float(r["goalsAgainst"])
        out[r["team"]] = {
            "xgf60": round(xgf * per60, 3),
            "xga60": round(xga * per60, 3),
            # Goals above / saved above what the shot quality predicts.
            "finishing60": round((gf - xgf) * per60, 3),
            "goaltending60": round((xga - ga) * per60, 3),
        }
    return out


def _board(stats: dict[str, dict], x: str, y: str) -> dict:
    points = [
        {"team": team, "logo_url": LOGO_URL.format(team=team), x: s[x], y: s[y]}
        for team, s in sorted(stats.items())
    ]
    return {
        "teams": points,
        "medians": {x: median(p[x] for p in points), y: median(p[y] for p in points)},
    }


def build_overview_boards(rows: list[dict], summary: list[dict]) -> dict:
    even = five_on_five(rows)
    special = {
        r["team"]: {
            "pp_pct": round(100 * r["powerPlayPct"], 2),
            "pk_pct": round(100 * r["penaltyKillPct"], 2),
        }
        for r in summary
    }
    return {
        "play": _board(even, "xgf60", "xga60"),
        "results": _board(even, "finishing60", "goaltending60"),
        "special": _board(special, "pp_pct", "pk_pct"),
    }
