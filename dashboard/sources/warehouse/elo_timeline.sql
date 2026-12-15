-- Every column here is a file a browser downloads, so the surrogate key no page
-- reads is left out, and Elo and probabilities are rounded to what the pages
-- show (one decimal, three for a probability). Rounded doubles compress to a
-- quarter of the size. The marts keep full precision.
select
    season,
    team_id,
    team_name,
    game_id,
    game_date,
    game_number,
    game_type,
    opponent_name,
    is_home,
    is_neutral_site,
    is_win,
    margin,
    round(elo_before, 1) as elo_before,
    round(elo_after, 1) as elo_after,
    round(opponent_elo_before, 1) as opponent_elo_before,
    round(elo_change, 1) as elo_change,
    round(pregame_win_probability, 3) as pregame_win_probability,
    was_upset_win
from marts.mart_elo_timeline
