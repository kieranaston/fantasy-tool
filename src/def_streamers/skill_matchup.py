"""Weekly QB/RB/WR/TE boards: usage (xFP/G) vs efficiency (FPOE/G)."""

from __future__ import annotations

from statistics import median
from typing import Any

from src.def_streamers.projection_pool import (
    SKILL_CHART_X_WEIGHT,
    SKILL_CHART_Y_WEIGHT,
    STREAMER_PROJ_LIMITS,
    canonical_team,
    rank_by_chart,
)
from src.loaders.nflverse import (
    chart_min_games,
    chart_weeks_available,
    espn_logo_url,
    fetch_schedules,
    load_roster_teams,
    pass_epa_allowed_adjusted,
    position_points_allowed,
    position_season_xfp,
    resolve_target_week,
)
from src.loaders.sleeper_adp import draft_season_from_sleeper_state

# Rolling window for the skill charts. Swept against next-week points
# (2021-2024 train, 2025 holdout): 5 weeks beat 3 (test Spearman 0.51 vs 0.43).
# Longer windows kept helping but with diminishing returns, and a wider window
# stops reflecting current role — 5 is the balance. See
# src/analysis/chart_param_sweep.py.
SKILL_WINDOW_WEEKS = 5

# Minimum games played inside the window before a player can chart. The sweep
# found a one-game minimum predicts better than two (see
# src/analysis/chart_param_sweep.py); the top-N cut is the real selector.
SKILL_MIN_GAMES = {
    "QB": 1,
    "RB": 1,
    "WR": 1,
    "TE": 1,
}

# Recency gate, independent of the averaging window: a player must have taken a
# snap within the last ``SKILL_RECENT_WEEKS`` weeks. The 5-week window keeps
# enough games for a stable rate, but without this an injured player who last
# played 4 weeks ago can still chart on one stale game.
SKILL_RECENT_WEEKS = 2

# Reference total-points floors (half-PPR over a full 5-week window). These are
# deliberately disabled in production: testing showed the floor shrinks the
# candidate pool below the display limit, forcing weaker players onto the board
# and lowering the actual-point percentile of the displayed set (0.53 with the
# floor vs 0.66 without). The top-N cut already handles thin roles, and one-game
# players are only ~2% of the board (near-average outcomes). Kept for the
# gating experiment in src/analysis/matchup_signal_test.py.
SKILL_MIN_TOTAL_POINTS = {
    "QB": 37.5,
    "RB": 26.25,
    "WR": 26.25,
    "TE": 22.5,
}
SKILL_FLOOR_MULTIPLIER = 0.0

# Pseudo-games of average production blended into each defense's season-to-date
# mean, so two games of data can't swing a score early in the season.
MATCHUP_SHRINK_GAMES = 2

# Positions whose matchup also weighs the opposing pass defense (pass EPA/play
# allowed, adjusted for the offense faced). Backtested 2021-25 against a
# player's points minus his own trailing 5-game average: for QB/WR/TE the blend
# beat points-allowed alone, and for RB (a running-game position) it did not.
# Plain points allowed, unadjusted for opponent, was the weakest version.
MATCHUP_USES_PASS_EPA = {"QB": True, "RB": False, "WR": True, "TE": True}


def _zscores(values: dict[str, float]) -> dict[str, float]:
    vals = list(values.values())
    mu = sum(vals) / len(vals)
    sd = (sum((v - mu) ** 2 for v in vals) / len(vals)) ** 0.5 or 1.0
    return {k: (v - mu) / sd for k, v in values.items()}


def _shrunk_means(
    rows: list[dict[str, Any]], key: str, shrink: float
) -> dict[str, float]:
    by_def: dict[str, list[float]] = {}
    for row in rows:
        team = canonical_team(row.get("defense"))
        if team and row.get(key) is not None:
            by_def.setdefault(team, []).append(float(row[key]))
    return {
        team: sum(vals) / (len(vals) + shrink) for team, vals in by_def.items()
    }


def defense_matchup_scores(
    allowed: list[dict[str, Any]],
    *,
    pass_epa: list[dict[str, Any]] | None = None,
    shrink: float = MATCHUP_SHRINK_GAMES,
) -> dict[str, dict[str, Any]]:
    """Score every defense against one position, softest first.

    ``allowed`` holds one row per defense-game with ``over_norm`` (points the
    defense gave up beyond what those players usually score). ``pass_epa``
    optionally adds ``epa_adj`` rows. With both, the score is the sum of the
    two standardized season-to-date means; otherwise it is points alone.

    Returns ``{team: {"pts", "rank", "games"}}``: ``pts`` is points per game
    allowed beyond the norm (positive = softer), ``rank`` is 1 for the softest.
    Empty when there is no data yet.
    """
    over = _shrunk_means(allowed, "over_norm", shrink)
    if not over:
        return {}
    score = dict(over)
    epa = _shrunk_means(pass_epa or [], "epa_adj", shrink)
    shared = [t for t in over if t in epa]
    if len(shared) >= 8:
        zo = _zscores({t: over[t] for t in shared})
        ze = _zscores({t: epa[t] for t in shared})
        score = {t: zo[t] + ze[t] for t in shared}
    games = {
        team: sum(1 for r in allowed if canonical_team(r.get("defense")) == team)
        for team in score
    }
    ordered = sorted(score, key=lambda t: score[t], reverse=True)
    return {
        team: {
            "pts": round(over[team], 2),
            "rank": ordered.index(team) + 1,
            "games": games[team],
        }
        for team in score
    }


def build_skill_matchup_board(
    position: str,
    *,
    season: int | None = None,
    week: int | None = None,
    stats_season: int | None = None,
    games: list[dict[str, Any]] | None = None,
    player_rows: list[dict[str, Any]] | None = None,
    roster_teams: dict[str, str] | None = None,
    max_players: int | None = None,
    points_allowed: list[dict[str, Any]] | None = None,
    pass_epa: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Assemble a weekly position board (QB/RB/WR/TE).

    Inclusion is the top N players by a composite of the chart axes
    (expected points per game and points over expected). Stats are the last
    ``SKILL_WINDOW_WEEKS`` calendar weeks this season before the slate, so a
    player who has not played recently ages off the chart.

    Each player also carries a matchup score for the week's opponent (see
    ``defense_matchup_scores``). It colours the name on the chart and does not
    affect who makes the board or the ranking. When ``player_rows`` is injected
    (tests) the matchup is skipped unless ``points_allowed`` is passed too, so
    nothing touches the network.
    """
    position = position.upper()
    if max_players is None:
        max_players = STREAMER_PROJ_LIMITS.get(position, 30)

    if season is None:
        season = draft_season_from_sleeper_state()
    if stats_season is None:
        stats_season = season
    if games is None:
        games = fetch_schedules(seasons=[season - 1, season, season + 1])
    if week is None:
        week = resolve_target_week(games, season)
    if roster_teams is None:
        roster_teams = load_roster_teams(season)
    injected_rows = player_rows is not None
    if player_rows is None:
        player_rows = position_season_xfp(
            stats_season,
            position,
            as_of_week=week,
            window=SKILL_WINDOW_WEEKS,
            roster_teams=roster_teams,
        )

    uses_epa = MATCHUP_USES_PASS_EPA.get(position, False)
    if points_allowed is None and not injected_rows:
        try:
            points_allowed = position_points_allowed(
                stats_season, position, before_week=week
            )
        except (FileNotFoundError, OSError):
            points_allowed = None
    if uses_epa and pass_epa is None and points_allowed and not injected_rows:
        try:
            pass_epa = pass_epa_allowed_adjusted(stats_season, before_week=week)
        except (FileNotFoundError, OSError, ValueError):
            pass_epa = None
    defense_scores = defense_matchup_scores(
        points_allowed or [], pass_epa=pass_epa if uses_epa else None
    )

    matchups: dict[str, tuple[str, bool, str]] = {}
    for g in games:
        if (
            g.get("season") != season
            or g.get("game_type") != "REG"
            or g.get("week") != week
        ):
            continue
        away = str(g["away_team"])
        home = str(g["home_team"])
        matchups[home] = (away, True, f"vs {away}")
        matchups[away] = (home, False, f"@ {home}")

    if not matchups:
        raise ValueError(f"No REG matchups for {season} week {week}")

    players: list[dict[str, Any]] = []
    for row in player_rows:
        team = canonical_team(row.get("team"))
        if not team:
            continue
        # Skill charts rank on recent performance, so bye-week players stay.
        opp, is_home, matchup_label = matchups.get(team, (None, None, ""))
        xfpts = round(float(row["xfpts"]), 2)
        actual = round(float(row["fantasy_points"]), 2)
        fpoe = round(float(row["fpoe"]) if "fpoe" in row else actual - xfpts, 2)
        score = defense_scores.get(opp) if opp else None
        players.append(
            {
                "player_id": row["player_id"],
                "player_name": row["player_name"],
                "last_name": row["last_name"],
                "team": team,
                "opponent": opp,
                "home": is_home,
                "matchup_label": matchup_label,
                "matchup_pts": score["pts"] if score else None,
                "matchup_rank": score["rank"] if score else None,
                "xfpts": xfpts,
                "fantasy_points": actual,
                "fpoe": fpoe,
                "games": int(row["games"]),
                "last_week": int(row.get("last_week", week)),
                "logo_url": espn_logo_url(team),
            }
        )

    # Keep anyone who has played; the top-N cut below is the real selector.
    # Early in the season count only the weeks the slate actually allows.
    weeks_available = chart_weeks_available(week, window=SKILL_WINDOW_WEEKS)
    min_games = chart_min_games(
        week,
        window=SKILL_WINDOW_WEEKS,
        floor=SKILL_MIN_GAMES.get(position, SKILL_WINDOW_WEEKS),
    )
    min_total_points = round(
        SKILL_MIN_TOTAL_POINTS.get(position, 0.0)
        * SKILL_FLOOR_MULTIPLIER
        * (weeks_available / SKILL_WINDOW_WEEKS),
        1,
    )
    # Recency gate: drop players whose last appearance is older than the cutoff,
    # so an injured player can't chart on a stale game inside the 5-week window.
    recent_cutoff = week - SKILL_RECENT_WEEKS
    players = [
        p
        for p in players
        if p["games"] >= min_games
        and p["last_week"] >= recent_cutoff
        and p["fantasy_points"] * p["games"] >= min_total_points
    ]

    players = rank_by_chart(
        players,
        x_key="xfpts",
        y_key="fpoe",
        x_weight=SKILL_CHART_X_WEIGHT,
        y_weight=SKILL_CHART_Y_WEIGHT,
        limit=max_players,
    )
    if not players:
        raise ValueError(f"No {position} rows built for {season} before week {week}")

    med_x = round(median(r["xfpts"] for r in players), 2)
    med_y = round(median(r["fpoe"] for r in players), 2)

    stats_note = (
        f"Top {max_players} {position}s by chart score "
        f"({SKILL_CHART_X_WEIGHT:.0%} xFP/G + {SKILL_CHART_Y_WEIGHT:.0%} FPOE/G); "
        f"last {SKILL_WINDOW_WEEKS} weeks in {stats_season} before week {week}"
    )
    if min_games > 0:
        stats_note += f"; min {min_games} games"
    stats_note += f"; played in the last {SKILL_RECENT_WEEKS} weeks"
    if min_total_points > 0:
        stats_note += f"; min {min_total_points:g} half-PPR points"

    return {
        "season": season,
        "week": week,
        "position": position,
        "stats_season": stats_season,
        "stat_seasons": [stats_season],
        "scoring": "half_ppr",
        "rolling_weeks": SKILL_WINDOW_WEEKS,
        "min_games": min_games,
        "min_total_points": min_total_points,
        "proj_limit": max_players,
        "stats_note": stats_note,
        "x_formula": (
            f"expected half-PPR per game, last {SKILL_WINDOW_WEEKS} weeks "
            f"this season before week {week}"
        ),
        "y_formula": (
            "points over expected per game = actual half-PPR/G − expected half-PPR/G"
        ),
        "matchup_formula": (
            f"Name colour: opponent's matchup rank vs {position}s, season to date "
            + (
                "(half-PPR points allowed beyond each player's norm + "
                "opponent-adjusted pass EPA/play)"
                if uses_epa and pass_epa
                else "(half-PPR points allowed beyond each player's norm)"
            )
            if defense_scores
            else ""
        ),
        "source": "sleeper_projections_ffopportunity",
        "medians": {
            "xfpts": med_x,
            "fpoe": med_y,
        },
        "players": players,
        "teams": players,
    }


def build_qb_board(**kwargs: Any) -> dict[str, Any]:
    return build_skill_matchup_board("QB", **kwargs)


def build_rb_board(**kwargs: Any) -> dict[str, Any]:
    return build_skill_matchup_board("RB", **kwargs)


def build_wr_board(**kwargs: Any) -> dict[str, Any]:
    return build_skill_matchup_board("WR", **kwargs)


def build_te_board(**kwargs: Any) -> dict[str, Any]:
    return build_skill_matchup_board("TE", **kwargs)
