# UVA Faculty Dataset

Builds a dataset of University of Virginia faculty by school, department and year (2000–present). It has two sources:

- **Registrar Records ("ureg")**: the Undergraduate and Graduate Records list faculty for 2005–2015. The pages were saved by hand because the site blocks scripts.
- **School websites via the Wayback Machine**: used to add bios, keywords and offices, and as the only source after 2015. Law is the pilot school.

[PROGRESS.md](PROGRESS.md) has the full methods, decisions, results and next steps. This file covers what's where.

## Pipeline

```
ureg_pages*/  ──ureg_layout_a_parser.py──▶  ureg_out/layout_*  ──combine_ureg_rosters.py──▶  ureg_out/ureg_roster_2005_2015.csv ─┐
                                                                                                                                  ├─ match_web_ureg.py ─▶ wayback_law/match/ ─┐
Wayback Machine ──wayback_law_scraper.py (discover → fetch → parse)──▶  wayback_law/faculty_<year>.csv ─────────────────────────────┘                                           │
                                                                                                   build_law_panel.py (all of the above) ─▶ wayback_law/panel/ ◀────────────────┘
```

Requirements: Python 3, `requests`, `beautifulsoup4`, `lxml`. The matcher uses only the standard library.

## Scripts

| File | What it does |
|---|---|
| `ureg_layout_a_parser.py` | Parses saved Registrar pages into rosters. It handles all three page layouts (A 2005–09, B 2010, C 2011–15), despite the name. Run once per folder: `--folder ureg_pages --prefix layout_a`, and likewise for `_b` and `_c` |
| `combine_ureg_rosters.py` | Merges the three layout rosters into one 2005–2015 table and adds the `core_suggested` flag |
| `wayback_law_scraper.py` | Wayback Machine pipeline for Law (`discover`, `fetch`, `inspect`, `parse`, `llm-prep`). Per-year settings, including roster URL and profile extractor, are in `CONFIG`. Set your contact in `USER_AGENT` before fetching |
| `match_web_ureg.py` | Matches website rosters to Registrar rosters (Law: each web year 2006–2015, and the 2006 directory, → the same ureg year). Labels everyone `both` / `web_only` / `ureg_only` with a reason |
| `build_law_panel.py` | Combined Law person-year table, 2005–2025: links Registrar and website records by name, computing ID, profile number, ORCID and the matcher's pairs; writes `wayback_law/panel/` |
| `llm_compare.py` | Step 8: Python extractors vs. Claude on 30 sampled Law profiles; `--round fhp_2006_14` is a second comparison for the 2006–2014 pages, in its own folder (`sample`; then either `run` — paid API calls, needs `pip install anthropic` and `ant auth login` or `ANTHROPIC_API_KEY` — or `export` / `import` to do it in a Claude chat; `score`) |

## Data folders

### `ureg_pages/`, `ureg_pages_b/`, `ureg_pages_c/`: saved Registrar pages (layouts A, B, C)
188 pages saved by hand in a browser, named `ureg_c<catoid>_e<ent_oid>[_n<navoid>].html`. **Hard to replace: keep them.** `*.html` is git-ignored, so a newly saved page must be added to git deliberately (`git add -f`).

Four of them have no faculty section and produce no rows: `ureg_c9_e530`, `ureg_c12_e729`, `ureg_c18_e1029` (School of Medicine) and `ureg_c23_e1448` (Curry Graduate 2009).

### `ureg_out/`: Registrar parser outputs
| File | Contents |
|---|---|
| `ureg_roster_2005_2015.csv` | **Main Registrar table:** one row per person per school-year, all layouts |
| `ureg_counts_by_school_year.csv` | Counts by school and year |
| `layout_{a,b,c}_roster.csv` | Per-layout rosters (input to the combine step) |
| `layout_{a,b,c}_listings.csv` | One row per line on the page (for audit) |
| `layout_{a,b,c}_headings.csv` | Lines that aren't people and how they were classified; check after every run |
| `cache/` | Two bot-check pages from an early scripted attempt, with no data |

### `wayback_law/`: Law website data
| File | Contents |
|---|---|
| `faculty_<year>.csv` (2006–2025, plus `faculty_2006_directory.csv`) | **Main website output:** one row per person per year (name, rank, scope, bio, keywords, education, office, identifiers, snapshot provenance, missingness codes) |
| `people.csv` | Draft person table: rows linked by name, computing ID, profile number or ORCID; `review_note` flags cases to check |
| `changelog.csv` | Roster URL, snapshot date and coverage per year |
| `panel/law_person_year.csv` | **Combined Law table:** one row per person-year, 2005–2025, with Registrar fields (`ureg_*`), website fields, `ureg_status` / `web_status` and `sources` |
| `panel/law_people.csv` | One row per person: `person_id`, name variants, years in each source, IDs, `review_note` |
| `panel/panel_counts.csv` | Per year: people, both / Registrar only / website only, scope counts |
| `manifest_{year}.json` | Every page fetched: URL, snapshot timestamp, days from the target date, cache file, status |
| `discover_{year}.csv`, `homepage_links_{year}.csv`, `homepage_captures_{year}.csv` | Candidate pages the rosters were chosen from |
| `cache/` | Raw archived pages, used by `parse`. They can be downloaded again, but slowly |
| `match/match_{2006_directory,2015}.csv`, `match/match_summary.csv` | Matcher results and agreement rates; recreated on every run |
| `match/match_decisions.csv` | **Hand decisions on doubtful name pairs.** The only file in `match/` that can't be recreated |
| `llm_compare/` | Step 8 files: `sample.csv`, `llm_inputs.zip` (chat upload bundle; gitignored), `out/*.json` (paid LLM answers; keep), `compare.csv`, `adjudicate.csv` (hand decisions; keep), `summary.csv`; `round1_original_python/` and `round2_fixed_python/` (the two scorings; keep) |

## Rebuilding outputs

Everything in `ureg_out/` and `wayback_law/` except the saved pages, the cache and `match_decisions.csv` can be recreated:

```
python ureg_layout_a_parser.py --folder ureg_pages   --prefix layout_a
python ureg_layout_a_parser.py --folder ureg_pages_b --prefix layout_b
python ureg_layout_a_parser.py --folder ureg_pages_c --prefix layout_c
python combine_ureg_rosters.py
# reads the cache, no network; --year 2005 writes faculty_2006_directory.csv (decision #33)
python wayback_law_scraper.py parse $(for y in $(seq 2005 2025); do printf -- "--year %s " $y; done)
python match_web_ureg.py          # default: the 2006 directory and every web year 2006–2015 vs. the same ureg year
python build_law_panel.py
```

## Missing from the repo

These Phase 0 files are referenced in PROGRESS.md but aren't in this folder or in git. As of 2026-11-28 they're in `~/Downloads`:

- `ureg_catalogs.csv`: every catalog ID with Record type, year and faculty-listing layout
- `school_names.csv`: names used in the Records mapped to canonical school names
- `school_year_matrix.csv` and `school_year_matrix_heatmap.png`: the coverage matrix (12 schools × 2000–2026)

`enumerate_catalogs.py` isn't on this computer. The early generic parser `ureg_parser.py` (in `~/Downloads`) was superseded by `ureg_layout_a_parser.py` and doesn't need to be added.

## Not needed

| Item | Status |
|---|---|
| `manifest_layout_a.csv` | Two-row example input from before `--folder` mode; superseded |
| `ureg_out/cache/` | Bot-check pages with no data (still tracked in git) |
| `__pycache__/`, `.DS_Store` | Created automatically; ignored by git, except one `.DS_Store` committed earlier |
