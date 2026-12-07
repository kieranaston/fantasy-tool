from src.nhl.boards import five_on_five
from src.nhl.dashboard import league_ranks


def test_league_ranks_direction_and_ties():
    values = {"A": 3.0, "B": 1.0, "C": 3.0}
    assert league_ranks(values, lower_is_better=False) == {"A": 1, "C": 1, "B": 3}
    assert league_ranks(values, lower_is_better=True) == {"B": 1, "A": 2, "C": 2}


def test_five_on_five_signs():
    row = {
        "team": "A",
        "situation": "5on5",
        "iceTime": "3600",
        "xGoalsFor": "2",
        "xGoalsAgainst": "3",
        "goalsFor": "4",
        "goalsAgainst": "1",
    }
    stats = five_on_five([row, {**row, "situation": "all"}])["A"]
    assert stats["finishing60"] == 2
    assert stats["goaltending60"] == 2
