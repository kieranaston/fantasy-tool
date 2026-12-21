"""NHL data: MoneyPuck season CSVs (advanced) and the NHL's own data feeds.

MoneyPuck data is free for non-commercial use with credit. Only fetch files
listed on https://moneypuck.com/data.htm.
"""

from __future__ import annotations

import csv
import io

import httpx

MONEYPUCK = "https://moneypuck.com/moneypuck/playerData/seasonSummary/{year}/regular/{kind}.csv"
NHL_API = "https://api.nhle.com/stats/rest/en"
NHL_WEB = "https://api-web.nhle.com/v1"


def _get(url: str, params: dict | None = None) -> httpx.Response:
    res = httpx.get(url, params=params, timeout=60, follow_redirects=True)
    res.raise_for_status()
    return res


def load_moneypuck(year: int, kind: str) -> list[dict[str, str]]:
    """``kind`` is "teams"; ``year`` is the season's starting year."""
    text = _get(MONEYPUCK.format(year=year, kind=kind)).text
    return list(csv.DictReader(io.StringIO(text)))


def load_standings(year: int) -> list[dict]:
    """Current standings, each row tagged with its three-letter ``team`` code."""
    rows = _get(f"{NHL_WEB}/standings/now").json()["standings"]
    season = int(f"{year}{year + 1}")
    if any(row["seasonId"] != season for row in rows):
        raise ValueError(f"Standings are not for season {season}")
    return [{**row, "team": row["teamAbbrev"]["default"]} for row in rows]


def load_team_report(year: int, report: str) -> list[dict]:
    """NHL team report ("summary", "penaltykill"), tagged with ``team`` codes."""
    codes = {t["id"]: t["triCode"] for t in _get(f"{NHL_API}/team").json()["data"]}
    season = f"{year}{year + 1}"
    # The NHL API rejects requests that don't match its strict shape: a season
    # range (not a single season), game type first, and all the paging/sort
    # fields. Missing or reordered pieces return a 400 "Unsupported request".
    rows = _get(
        f"{NHL_API}/team/{report}",
        {
            "isAggregate": "false",
            "isGame": "false",
            "start": 0,
            "limit": 50,
            "sort": '[{"property":"teamId","direction":"ASC"}]',
            "cayenneExp": f"gameTypeId=2 and seasonId<={season} and seasonId>={season}",
        },
    ).json()["data"]
    return [{**row, "team": codes[row["teamId"]]} for row in rows]
