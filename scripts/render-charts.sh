#!/usr/bin/env bash
# Render every board in charts/ to a static page under dist/charts/.
#
# One definition of the render, used by the pipeline and by anyone checking
# their work locally, so what CI publishes is what was seen before the push.
#
# The layout is directory-per-board, because the pages link to each other with
# absolute paths (/charts/season/) and a static host resolves those to an
# index.html inside the folder. index.yml is the exception: it is the folder
# itself.
#
# Run from the repository root, with a warehouse at data/warehouse.duckdb.
set -euo pipefail

OUT="${1:-dist/charts}"

if [ ! -f data/warehouse.duckdb ]; then
    echo "ERROR: no warehouse at data/warehouse.duckdb." >&2
    echo "Build one with the pipeline, or fetch the published copy:" >&2
    echo "  curl -fsSL -o data/warehouse.duckdb \\" >&2
    echo "    https://github.com/CameronSpilker/full-data-stack-lab/releases/download/warehouse-latest/warehouse.duckdb" >&2
    exit 1
fi

rm -rf "$OUT"
mkdir -p "$OUT"

# A phone gets its own copy of every board, 400 wide with the columns stacked,
# because a board is one drawing at one width. Written from the same YAML into
# charts/m/ and rendered to $OUT/m/. See scripts/phone_boards.py.
python3 scripts/phone_boards.py charts > /dev/null

JOBS="$(mktemp)"
trap 'rm -f "$JOBS"' EXIT

# meta.yml is the folder's shared style and files starting with an underscore
# are pieces boards extend, so neither is ever rendered. Everything else in
# charts/ is a page.
#
# queue_boards <subdir> <season or ""> [board to skip...] lists every board,
# and its phone copy, to be drawn into $OUT/<subdir>.
queue_boards() {
    local sub="$1" season="$2"
    shift 2
    local skip=" $* " folder board name target
    for folder in "" m/; do
        for board in charts/"$folder"*.yml; do
            name="$(basename "$board" .yml)"
            case "$name" in
                meta|_*) continue ;;
            esac
            case "$skip" in
                *" $name "*) continue ;;
            esac
            target="$OUT/$folder$sub"
            [ "$name" = index ] || target="$target$name/"
            # "-" for the latest season: xargs joins a line that ends in a
            # space to the one after it.
            echo "$board ${target}index.html ${season:--}" >> "$JOBS"
        done
    done
}

# Draws one queued board. Output is held and printed in one piece, because
# several run at once and their warnings would otherwise interleave.
render_one() {
    local board="$1" target="$2" season="$3" opts=() log
    [ "$season" = "-" ] || opts=(--var "season=$season")
    mkdir -p "$(dirname "$target")"
    # No --allow-chart-errors on purpose: a chart whose query broke should
    # fail the run rather than publish a page with a hole in it.
    if log="$(dct render "$board" --format html --output "$target" "${opts[@]}" 2>&1)"; then
        printf '  %s -> %s\n%s\n' "$board" "$target" "$log"
    else
        printf 'FAILED: %s %s\n%s\n' "$board" "${opts[*]}" "$log" >&2
        return 1
    fi
}
export -f render_one

# The latest season, with the season variable left unset, so every query
# falls back to the newest season in its own mart. This is /charts/.
queue_boards "" ""

# Every other season the banner offers (charts/_header.yml, `season_options`:
# the latest two) gets its own copy of every board under /charts/<label>/,
# because a static page cannot keep the season dropdown `dct serve` draws.
# The banner's season switch links the copies. Asked of the warehouse rather
# than written here, so the archive moves on by itself when a season starts.
#
# Three boards have no copy. The scorecard is served live and takes the
# season as a URL parameter, which is where the banner sends a reader on an
# older season. The matchup and tournament boards only ever describe the
# newest season: odds are priced on the ratings teams carry now, and the
# bracket is only simulated for the season in progress.
ARCHIVE="$(python3 - <<'PY'
import duckdb
with duckdb.connect("data/warehouse.duckdb", read_only=True) as con:
    # The same list as `season_options`, less the latest, which is /charts/.
    offered = con.sql(
        "SELECT season FROM (SELECT DISTINCT season FROM marts.mart_team_season)"
        " ORDER BY season DESC LIMIT 2"
    ).fetchall()
for (season,) in offered[1:]:
    print(season, f"{season - 1}-{str(season)[2:]}")
PY
)"

while read -r season label; do
    [ -n "$season" ] || continue
    echo "Archive: the $label season, under $OUT/$label/"
    queue_boards "$label/" "$season" scorecard matchup tournament
done <<< "$ARCHIVE"

# One board per core at a time. Rendering was the longest step of the nightly
# run when it drew them one after another. xargs exits non-zero if any board
# failed, which stops the script here.
xargs -P "$(nproc)" -L 1 bash -c 'render_one "$@"' _ < "$JOBS"

# Additions to every page's <head>, all things a board's YAML cannot say.
# They live in scripts/charts-head.html:
#
# The display face. Headings, numbers and the banner are set in Oswald, the
# condensed capitals a scoreboard uses. Every stack that names it falls back
# to a narrow system face, so a blocked font request changes letterforms and
# nothing else.
#
# Team logos. dbt Charts will not put an <image> in a chart, so logos are
# added in the browser from the files the Evidence dashboard serves at
# /evidence/logos/, the same way its TeamCrest does it: a logo appears only
# once its file has loaded, so a team without one shows no broken image.
# Two kinds of place get one. A crest drawn by the templates (<g
# class="crest" id="...-crest-<team_id>">, the leaderboards, the scatters,
# the name plate, the scoreboard) swaps its code for the logo. And any other
# text that is exactly a team's name, looked up in the logos' manifest.json,
# gets the logo in front of it: table cells, bar labels, a KPI.
#
# A redirect. A narrow screen on /charts/rankings/ goes to
# /charts/m/rankings/ and a wide one goes back.
#
# The same script then moves the fonts and the board script, identical on
# every page, out to files the browser fetches once.
python3 scripts/finish_charts.py "$OUT"

echo "Rendered $(find "$OUT" -name '*.html' | wc -l | tr -d ' ') pages into $OUT."
