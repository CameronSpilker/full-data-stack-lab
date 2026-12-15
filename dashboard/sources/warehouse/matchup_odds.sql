-- Every pair is stored once, in team_id order, because a grid holding each
-- matchup both ways is twice the rows for none of the information. A page
-- reading it from one team's point of view has to put the mirror back, which
-- is what the matchup page's `oriented` query does.
--
-- The efficiency-only and Elo-only columns are the two halves of the blend
-- the model ships, unweighted. They are not alternative predictions: the
-- blend is the prediction, and these say where it came from.
--
-- Every column here is a file a browser downloads, so the surrogate key no page
-- reads is left out, and margins and probabilities are rounded to what the
-- page shows. Rounded doubles compress to a fraction of the size.
select
    season,
    team_id,
    team_name,
    conference_name,
    opponent_team_id,
    opponent_name,
    opponent_conference,
    -- Each side's colour for drawing the pair together: primaries, or a
    -- secondary where the two are alike (transform/macros/team_colors.sql).
    team_display_color,
    opponent_display_color,
    round(predicted_margin_neutral, 1) as predicted_margin_neutral,
    round(predicted_margin_at_home, 1) as predicted_margin_at_home,
    round(predicted_margin_efficiency_only, 1) as predicted_margin_efficiency_only,
    round(predicted_margin_elo_only, 1) as predicted_margin_elo_only,
    round(win_probability_neutral, 3) as win_probability_neutral,
    round(win_probability_at_home, 3) as win_probability_at_home,
    round(win_probability_efficiency_only, 3) as win_probability_efficiency_only,
    round(win_probability_elo_only, 3) as win_probability_elo_only
from marts.mart_matchup_odds
