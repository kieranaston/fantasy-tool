"""Refresh NHL overview charts and team dashboards → docs/data/nhl/."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from src.export.json_writer import utc_now_iso, write_json
from src.nhl.boards import build_overview_boards
from src.nhl.dashboard import build_dashboards
from src.nhl.loaders import load_moneypuck, load_standings, load_team_report

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "data" / "nhl"


def season_start_year(today: date) -> int:
    """Seasons start in October; before then, show the season just finished."""
    return today.year if today.month >= 10 else today.year - 1


def main() -> None:
    year = season_start_year(date.today())
    meta = {"season": f"{year}-{(year + 1) % 100:02d}", "last_updated": utc_now_iso()}

    # Each source is fetched once and covers every team. Everything is built
    # before anything is written, so a failed fetch keeps yesterday's files.
    team_rows = load_moneypuck(year, "teams")
    summary = load_team_report(year, "summary")
    boards = build_overview_boards(team_rows, summary)
    teams = build_dashboards(
        load_standings(year),
        team_rows,
        summary,
        load_team_report(year, "penaltykill"),
    )

    write_json(OUT_DIR / "overview.json", {**meta, "boards": boards}, {"season", "boards"})
    write_json(OUT_DIR / "teams.json", {**meta, "teams": teams}, {"season", "teams"})
    print(f"  {meta['season']}: {len(boards)} charts, {len(teams)} team dashboards")


if __name__ == "__main__":
    main()
