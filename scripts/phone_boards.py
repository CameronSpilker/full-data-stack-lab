"""Write a phone-width copy of every board, from the same YAML.

A board is one drawing at one width. The desktop boards are 1200 wide, so on a
phone the whole drawing shrank to a third of its size and nothing on it could
be read. This writes a second copy of each board into charts/m/, 400 wide,
with its columns stacked, and the page script (scripts/charts-head.html) sends
a phone there. Queries, charts and copy are the board's own: only the layout
and a few heights change, so there is one place to edit a board and no second
one to forget.

charts/m/ is generated, never committed. scripts/render-charts.sh writes it
before rendering and api/index.py writes it when it lays out the live boards.

Usage: python scripts/phone_boards.py [charts-dir]
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import yaml

WIDTH = 400
SUBFOLDER = "m"

# Heights the templates need at phone width, by template. The templates lay
# themselves out differently below 480 (see `narrow` in each).
TEMPLATE_HEIGHTS = {
    "court_banner": 206,
    "team_hero": 96,
    "matchup_scoreboard": 210,
    "team_pair_bars": 440,
    "team_scatter": 460,
}

# A leaderboard row is taller here than on a desktop, because its bar goes
# under the name: rows times 46.
LEADERBOARD_HEIGHTS = {"index": 460, "rankings": 736, "season": 920, "tournament": 736}

# Charts that repeat the one above them once the columns are stacked.
DROPPED = {("season", "top_20_table")}

# Columns a phone table leaves out, by board and chart. About four fit: who,
# and the numbers the table is named for. The rest are on a wider screen. A
# name here that the query no longer returns fails the render, by design.
HIDDEN_COLUMNS = {
    ("rankings", "full_table"): [
        "conference_name", "adjusted_offensive_efficiency",
        "adjusted_defensive_efficiency", "adjusted_tempo", "offense_rank",
        "defense_rank", "elo_rating", "made_tournament", "tier",
    ],
    ("rankings", "tier_table"): ["avg_offense", "avg_defense"],
    ("season", "conference_table"): [
        "team_count", "ncaa_bids", "ncaa_tournament_wins", "best_team",
    ],
    ("model", "scoreboard"): [
        "log_loss", "brier_skill_score", "mean_absolute_margin_error",
        "mean_margin_bias", "games_scored", "forecast", "band",
    ],
    ("tournament", "field_table"): [
        "conference_name", "region_name", "record", "adjusted_efficiency_margin",
        "reached_sweet_16", "expected_wins",
    ],
    ("matchup", "gauntlet_table"): [
        "conference", "opponent_record", "efficiency_probability",
        "elo_probability", "disagreement",
    ],
    ("scorecard", "results_table"): ["venue", "pregame_win_probability", "upset"],
}


def _phone_style(style: dict[str, Any]) -> None:
    """Spend less of a narrow screen on margins and on the size of a number."""
    style["frame"] = {"margin": 6, "card_gap": 10, "card_padding": 16}
    charts = style["charts"]
    charts["kpi"]["value"]["font"]["size"] = 28


def _wide_kpi(chart: dict[str, Any]) -> bool:
    """A KPI that needs the full width: a team's name, or a long second line."""
    support = chart.get("support") or {}
    named = "favourite" == chart.get("value") or chart.get("value") == "team_name"
    return named or len(str(support.get("label", ""))) > 20


def _is_small_kpi(chart: dict[str, Any] | None) -> bool:
    return bool(chart) and chart.get("type") == "kpi" and not _wide_kpi(chart)


def _stack(rows: list[Any], charts: dict[str, Any]) -> list[Any]:
    """Every row's columns, one under the other. KPIs stay two to a row."""
    out: list[Any] = []
    kpis: list[str] = []

    def flush() -> None:
        while kpis:
            pair = [kpis.pop(0) for _ in range(min(2, len(kpis)))]
            out.append({"cols": pair} if len(pair) == 2 else pair[0])

    def walk(item: Any) -> None:
        if isinstance(item, dict) and ("cols" in item or "rows" in item):
            for child in item.get("cols") or item.get("rows"):
                walk(child)
        elif _is_small_kpi(charts.get(item) if isinstance(item, str) else None):
            kpis.append(item)
        elif not isinstance(item, str) or item in charts:
            flush()
            out.append(item)

    for row in rows:
        walk(row)
    flush()
    return out


def phone_board(name: str, board: dict[str, Any]) -> dict[str, Any]:
    """One board's phone copy."""
    charts = board.get("charts") or {}
    board["extends"] = ["./_header.yml"]
    board.pop("aliases", None)
    for key, chart in charts.items():
        style = chart.setdefault("style", {})
        template = chart.get("template")
        height = TEMPLATE_HEIGHTS.get(template)
        if template == "team_picker":
            height = 96 if chart["options"].get("variable_2") else 44
        if template == "team_leaderboard":
            height = LEADERBOARD_HEIGHTS[name]
        if height:
            style["min_height"] = style["max_height"] = height
        for column in HIDDEN_COLUMNS.get((name, key), []):
            style.setdefault("columns", {}).setdefault(column, {})["visible"] = False
    for board_name, key in DROPPED:
        if board_name == name:
            del board["queries"][charts.pop(key)["query"]]
    board["rows"] = _stack(board.get("rows") or [], charts)
    return board


def write(charts_dir: Path) -> Path:
    """Write every phone copy under `charts_dir`, and return their folder."""
    target = charts_dir / SUBFOLDER
    target.mkdir(exist_ok=True)
    for source in sorted(charts_dir.glob("*.yml")):
        # Links between boards stay inside the phone copies, and there is no
        # pointer to hover with.
        text = (
            source.read_text(encoding="utf-8")
            .replace("'/charts/", f"'/charts/{SUBFOLDER}/")
            .replace("to sort it, or to filter to one conference or tier", "to sort it")
            .replace("Hover a logo for the team, click it", "Tap a logo for the team, twice")
        )
        data = yaml.safe_load(text)
        if source.stem == "meta":
            data["width"] = WIDTH
            _phone_style(data["style"])
        elif not source.stem.startswith("_"):
            data = phone_board(source.stem, data)
        (target / source.name).write_text(
            yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=1000),
            encoding="utf-8",
        )
    return target


if __name__ == "__main__":
    print(write(Path(sys.argv[1] if len(sys.argv) > 1 else "charts")))
