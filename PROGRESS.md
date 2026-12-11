# UVA Faculty Dataset: Progress & Methods Log

Running record of what has been built, what was found, what was decided and why, and what comes next. Written for two readers:

1. **Whoever works in this repo next** (including Claude Code): how each script works, how to run it, its current state, and the known quirks.
2. **A researcher replicating this at another university:** the general procedure is stated alongside UVA's results.

**Last updated:** 2026-12-03

---

## 0. Quick start for this repo

### Goal
A dataset of all UVA faculty by school/department by year (2000–present), plus a replicable methodology.

### Where things stand
| Phase | Description | Status |
|---|---|---|
| 0 | Source inventory (catalogs, schools, coverage matrix) | ✅ Done |
| 1 | Registrar (ureg) rosters 2005–2015 | ✅ Parsed and combined. By-hand fixes and inclusion decisions open (§9) |
| 2 | Website enrichment for 2005–2015, school by school | 🟡 **In progress: Law pilot.** 2005 and 2015 fetched, parsed and matched to ureg (§5.9) |
| 3 | 2016–present, Wayback only | 🟡 **Law 2016–2025 fetched + parsed** (§5.10–5.12). Other schools not started |
| 4 | 2000–2004 from print Records | ⬜ Scope undecided |

### Immediate next step
**Law website data so far:** 2005 and 2015–2025 are fetched and parsed (12 years, 1,184 person-years). 2005 and 2015 are matched to the ureg: 91% (2006) and 98% (2015) of ureg regular faculty are found on the website (§5.9). The site moved from Lotus Notes to Drupal 7 between Aug 2016 and Aug 2017, and to the current Drupal template between Jun and Sep 2023 (§5.10–5.12).

**Now:** Law website 2006–2025 is fetched, parsed and matched (§5.17); the combined table has 2,566 person-years and 381 people for 2005–2025 (§5.16). Next: the LLM spot-check of the 2006–2014 templates (the hybrid check), then the §9 inclusion decisions. The old web "2005" data is the 2006 directory source (decision #33).

Always **parse all years in one command** (`people.csv` and `changelog.csv` are rebuilt from the years passed). Other candidates afterwards: step 5a (2005 bios), step 6 (`fhpmediasub` keywords), step 8 (Python vs. LLM).

### Repo layout
See [README.md](README.md) for a file-by-file guide (added 2026-11-28).
```
facultyScrape/
├── README.md                      what each file and folder is
├── PROGRESS.md                    this file
├── ureg_layout_a_parser.py        Registrar faculty-list parser (all layouts, despite the name)
├── combine_ureg_rosters.py        merges layout A/B/C rosters into one 2005–2015 table
├── wayback_law_scraper.py         Wayback Machine roster + profile scraper (Law)
├── match_web_ureg.py              website ↔ ureg matcher
├── manifest_layout_a.csv          example manifest (superseded by --folder mode)
├── ureg_pages/                    saved Registrar pages, layout A (2005–2009)   [tracked; *.html ignored for new files]
├── ureg_pages_b/                  saved Registrar pages, layout B (2010)
├── ureg_pages_c/                  saved Registrar pages, layout C (2011–2015)
├── ureg_out/                      parser and combine outputs
└── wayback_law/                   Wayback outputs per year, match/ results, cache/  [cache gitignored]
```
**Not in the repo:** `ureg_catalogs.csv`, `school_names.csv`, `school_year_matrix.csv` and `school_year_matrix_heatmap.png` are in `~/Downloads` (never committed). `enumerate_catalogs.py` isn't on this computer; `ureg_parser.py` (in `~/Downloads`) is superseded.

`.gitignore` (added 2026-11-19): `*.html`, `ureg_out/cache/`, `wayback_law/cache/`, `__pycache__/`, `*.pyc`, `.DS_Store`. Files committed before it (`.DS_Store`, saved `ureg_pages/` HTML, 2 `ureg_out/cache/` and 5 `wayback_law/cache/` pages) are still tracked until removed with `git rm --cached`.

### Environment
Python 3 (Anaconda on macOS). `pip install requests beautifulsoup4 lxml`. No other dependencies.

---

## 1. Project definitions

- **Unit of observation:** one faculty member × one academic year (person-year), linked to a person-level table.
- **Year convention:** academic year labeled by its start year (2010 = 2010–11). Website snapshots target **August 15** of that year.
- **Target fields:**

| Field | Expected source |
|---|---|
| Faculty Name | Registrar Record (ureg); school website |
| Rank | ureg; website |
| Identifiers (Google Scholar, ORCID; SSRN for Law) | Mostly external linkage; occasionally on profiles |
| Website Link | School website roster |
| Bio | Profile page |
| Research Interests | Profile page |
| Key Words | Profile page (stated tags only; derived keywords kept separate) |
| Dept Address | School-level page |
| Office Number | Profile page or directory |

- **Missingness codes** (used in every output cell that has no value):
  - `not_archived`: the page has no Wayback snapshot within the window
  - `not_present`: the page was archived but the field isn't on it
  - `not_applicable`: the field couldn't exist that year (ORCID before 2012; Google Scholar profiles before 2011)

---

## 2. Phase 0: Source inventory (done)

### 2.1 Catalog enumeration
**General procedure.** List every edition of the online catalog and its internal ID. On Acalog / Modern Campus sites each edition has a `catoid`. The catalog dropdown shows only current editions, so use the catalog archive page, and confirm by trying `index.php?catoid=N` over the ID range. Non-existent IDs may redirect to the current catalog instead of erroring.

**UVA result** (`ureg_catalogs.csv`):
- catoids 1–73 checked. 52 are real catalogs; 21 (4, 5, 8, 13–16, 20, 35, 36, 51, 56, 59, 60, 63–66, 69–71) redirect to the 2026–27 Undergraduate Record and are not catalogs.
- **Undergraduate Record** and **Graduate Record**: 2005–06 to 2026–27, 22 editions each, no gaps.
- **Summer Record**: 2005–2012. Excluded (no faculty listings).
- No separate Law or Medicine Records; professional schools are in the Graduate Record.
- **Online archive begins 2005**; 2000–2004 aren't online.

catoids for Records with faculty listings (also hard-coded in `ureg_layout_a_parser.py` as `CATALOGS`):

| Year | Graduate | Undergraduate |
|---|---|---|
| 2005 | 2 | 1 |
| 2006 | 9 | 7 |
| 2007 | 12 | 11 |
| 2008 | 18 | 17 |
| 2009 | 23 | 22 |
| 2010 | 26 | 25 |
| 2011 | 28 | 27 |
| 2012 | 30 | 31 |
| 2013 | 34 | 33 |
| 2014 | 38 | 37 |
| 2015 | 40 | 39 |

### 2.2 Where faculty are listed
| Years | Listed? | Layout | Page |
|---|---|---|---|
| 2005–2009 | Yes, both Records | **A** | Section of the school info page: `preview_entity.php?catoid=…&ent_oid=…#faculty` |
| 2010 | Yes | **B** | Standalone page via "Faculty for the [school]" link: `content.php?catoid=…&navoid=…` |
| 2011–2015 | Yes | **C** | Standalone page via "Faculty" in the school's top nav: `content.php?catoid=…&navoid=…` |
| 2016–2026 | **No** | none | Faculty lists dropped from both Records after 2015–16 |

School-level exceptions: **Medicine** clinical faculty never listed (basic-science departments appear under GSAS, §3.5). **Batten** faculty first listed 2011–12. **Architecture** (Graduate 2005) and **A&S** (Undergraduate 2009) have a faculty section but no link to it.

### 2.3 Schools
12 canonical schools: Architecture, Arts & Sciences, Batten, Commerce, Continuing & Professional Studies, Darden, Data Science, Education, Engineering, Law, Medicine, Nursing. Name changes are in `school_names.csv`. Founded during the period: Batten (2007), Data Science (Sept 2019, from the Data Science Institute, est. 2013).

### 2.4 Coverage matrix (`school_year_matrix.csv`)
| Status | School-years | Share of existing |
|---|---|---|
| `listed` (ureg reference available) | 104 | 35% |
| `not_listed` (Wayback needed) | 144 | 48% |
| `catalog_not_online` (2000–2004) | 50 | 17% |
| `school_not_founded` | 26 | — |

---

## 3. Phase 1: Registrar rosters (done)

### 3.1 Retrieval: pages are saved by hand
records.ureg.virginia.edu returns a **bot-verification page** ("verify that you're not a robot") to scripts. This is deliberate, so **do not automate retrieval or try to get around it**. Pages are saved by hand in a browser with this bookmarklet (a bookmark whose URL is this line):

```
javascript:(()=>{const p=new URLSearchParams(location.search);const n=`ureg_c${p.get('catoid')}_e${p.get('ent_oid')||'0'}_n${p.get('navoid')||'0'}.html`;const a=Object.assign(document.createElement('a'),{href:URL.createObjectURL(new Blob([document.documentElement.outerHTML],{type:'text/html'})),download:n});a.click();})();
```

File names: `ureg_c<catoid>_e<ent_oid>[_n<navoid>].html`. The parser reads year and Record from the catoid and the school from the page heading. Pages saved: 80 (A), 16 (B), 90 (C).

Missing pages (no faculty section exists): 2007 Undergraduate A&S, 2009 Graduate Education. Medicine pages have no faculty section and can be deleted.

### 3.2 `ureg_layout_a_parser.py`
One parser for all three layouts (the faculty lists use the same text format; only the surrounding page differs).

**Usage**
```
python ureg_layout_a_parser.py --folder ureg_pages   --prefix layout_a
python ureg_layout_a_parser.py --folder ureg_pages_b --prefix layout_b
python ureg_layout_a_parser.py --folder ureg_pages_c --prefix layout_c
python combine_ureg_rosters.py
```
Other inputs: `--html FILE --year Y --school S [--record Graduate|Undergraduate]`, `--text FILE` (plain text, one line per entry; handy for tests), `--manifest CSV`.

**Where it starts reading:** the `#faculty` anchor (layout A), else a heading whose text is exactly "Faculty", else the first h1/h2 containing "Faculty" (layouts B/C). It stops at the next h1/h2 that isn't a faculty heading, or at "Return to:" / "Print" / "Help".

**How lines are classified** (by text, not HTML tags; `classify()`):

| Kind | Example | Effect |
|---|---|---|
| `unit` | "Department of Physics", "Corcoran Department of History", "Office of the Dean of …" | sets department |
| `program` | "Landscape Architecture" | sets sub-unit |
| `rank` | "Professors", "Retired Faculty", "Adjunct", "Program Director", "Dean:" | sets rank and faculty type |
| `entry` | "W. G. Clark, Jr., B.Arch., Edmund S. Campbell Professor of Architecture" | a person |
| `skip` / `stop` | page tabs, vacancies, prose, contact details / "Return to:" | ignored / end |
| `unparsed` | anything else | logged in the headings file |

**Key rules**
- Rank comes from the group heading (many lines have no title); if the heading has no rank ("Visiting"), from the person's title.
- Faculty type from heading words: `regular`, `retired`, `emeritus`, `adjunct`, `visiting`, `honorary`, `general faculty`, `lecturer`, `instructor`, `research`, `affiliated`, `secondary appointment`, `postdoctoral`, `in residence`, `coordinator`, `joint appointment`, `courtesy`, `professor of practice`, `program administration`, `administrative and professional`, `administration`. `adjunct`, `emeritus`, `courtesy` are also taken from a person's own title.
- A bare name (no commas) is a person if it follows a person or a rank heading, or contains a middle initial; otherwise it's a program.
- People in the Dean's office are merged with their faculty listing; people listed *only* there are flagged `admin office only; may be staff`.
- Source typos are kept as written.

**Patterns handled** (all found on real pages): named departments and departments with commas; "Jr." in names vs. in chair titles; degrees spaced ("B. A."), without periods ("PhD"), with institutions ("M.A. (Oxon.)"), non-US ("Licenciado en Derecho", "Diplôme"), spelled out ("Doctor of Humanities"), run into the title, after the name without a comma, or continued on the next line; nursing credentials ("RN", "FAAN", "APRN-BC"); honorifics ("Judge"); name particles ("al-Rahim"); a period instead of a comma before degrees ("Brian H. Annex. M.D."); titles continued on the next line; repeated "Faculty" headings (Darden 2008–09); 2012+ page tabs ("About", "Academic Rules", …); group headings in `<h2>` vs `<h3>` (Darden 2014).

**Outputs** (`ureg_out/`):
- `<prefix>_listings.csv`: one row per line in the Record (degrees, raw line, rank source).
- `<prefix>_roster.csv`: one row per person per school-year, Graduate and Undergraduate Records combined. Columns: `year, records, school, department, name, rank, faculty_type, titles, n_listings, flag, source_url`.
- `<prefix>_headings.csv`: every non-person line and how it was classified.

**Check after every run:** rows in the headings file classified `unparsed` or `program`. A misread department or name shows up there even when the roster looks plausible. Legitimate `program` rows: Architecture / Landscape Architecture, "Religion, Culture, and Social Theory", SCPS program names. Legitimate `unparsed`: SCPS committee names.

**Regression targets** (real pages; expected results with the current parser):

| Saved page | School-year | Expected |
|---|---|---|
| `ureg_c23_e1452.html` | Darden 2009 (A) | 191 listings, 179 people, 0 unparsed |
| `ureg_c26_e0_n687.html` | Graduate A&S 2010 (B) | 941 listings, 908 people, 0 unparsed |
| `ureg_c28_e0_n758.html` | Graduate A&S 2011 (C) | 923 listings, 892 people, 0 unparsed |
| `ureg_c38_e0_n2179.html` | Darden 2014 (C) | 132 listings, 123 people: 68 regular (34/19/15), 30 A&P, 20 adjunct, 5 lecturer |

A good first task in Claude Code: turn these into a `tests/` folder (pytest), plus `--text` fixtures for the line patterns above, so parser changes can't silently break earlier years.

**Remaining by-hand fixes** (can't be resolved from text): "Li, Lei," / "Lei, Li," (2008 Undergraduate and 2010 Graduate A&S, surname first); Martin Wu (2009 Graduate A&S); George Sampson and Scot French (2010 Undergraduate Architecture), bare names read as programs. Check the person listed after each; their `program` may be wrong too.

### 3.3 `combine_ureg_rosters.py`
Merges the three roster files into `ureg_out/ureg_roster_2005_2015.csv` (adds `layout` and `core_suggested`) and `ureg_out/ureg_counts_by_school_year.csv`.

`core_suggested` is a **flag, not a filter**: `yes` unless SCPS, retired, emeritus, honorary, administrative and professional, or Dean's-office-only.

### 3.4 Results
22,752 person-school-years. Core counts by year:

| 2005 | 2006 | 2007 | 2008 | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1,622 | 1,674 | 1,543 | 1,785 | 1,873 | 1,892 | 1,878 | 1,793 | 1,783 | 1,926 | 1,953 |

### 3.5 Record changes (not parser errors; they affect comparability)
| Change | Years | Effect |
|---|---|---|
| Retired/emeritus groups dropped from every school | from 2009 | all-listed counts fall |
| Law "Adjunct and Part-time Faculty" dropped | from 2007 | Law ~160 → ~100 |
| SCPS list roughly halved | from 2008 | ~100 → ~50 |
| Darden honorary appointments grew | 2005 → 2009 | 25 → 54 |
| Nursing degrees without periods + credentials | from 2008 | format only |
| Darden: honorary/visiting/general-faculty groups replaced by "Administrative and Professional" and "Adjunct" | from 2012 | |
| Nursing instructors listed in much larger numbers | from 2012 | 4 → ~35 |
| Architecture lecturers halved | from 2014 | 32 → 16 |
| Medicine Cell Biology, Biochemistry missing from GSAS | 2012–2013 | back in 2014 |
| Departments renamed / punctuation varies | various | needs a department-name mapping |
| No Undergraduate A&S page | 2007 | **A&S 2007 undercount** (Undergraduate-only people missing, e.g., most of Music) |

Coverage findings: Medicine's basic-science departments (Biochemistry & Molecular Genetics, Cell Biology, Microbiology, Molecular Physiology, Pharmacology, Public Health Sciences) are listed under GSAS; clinical departments never. Darden lists full faculty every year. SCPS lists mostly administrators and adjunct instructors.

---

## 4. Phase 2 plan

1. **Law pilot** (current): website roster + profiles for 2005 and 2015 from the Wayback Machine.
2. **Match** website rosters to ureg rosters for the same year; measure agreement (both / web only / ureg only). The 2015 agreement rate is the calibration for 2016+.
3. **Python vs. LLM** on ~30 profiles from two schools, scored field by field.
4. Repeat school by school.

---

## 5. Wayback scraper: `wayback_law_scraper.py` (Law pilot)

### 5.1 Commands
```
python wayback_law_scraper.py discover --year 2005 --year 2015   # find candidate roster pages
python wayback_law_scraper.py fetch    --year 2005 [--no-profiles] # download roster (+ profiles)
python wayback_law_scraper.py inspect  --year 2005                # link patterns, classes, sample text
python wayback_law_scraper.py parse    --year 2005 --year 2015    # extract fields -> CSVs
python wayback_law_scraper.py llm-prep --year 2015                # cleaned HTML + prompt for an LLM
```
`--year` is repeatable; allowed years are the keys of `CONFIG` (2005, 2015, 2025).

**Before first use:** replace `YOUR_EMAIL_HERE` in `USER_AGENT`. The Internet Archive asks automated users to identify themselves.

### 5.2 Settings and CONFIG
Global settings at the top: `DELAY = 2.0` s between requests; `ROSTER_WINDOW_DAYS = 60`; `PROFILE_WINDOW_DAYS = 180`; retries 3 with backoff on 429/5xx.

Per-year `CONFIG[year]` keys:

| Key | Meaning |
|---|---|
| `target` | snapshot target date, `YYYY0815` |
| `roster_url` | the faculty roster page (chosen by hand from `discover` output) |
| `roster_window_days`, `profile_window_days` | optional per-year overrides of the windows |
| `pagination_regex` | links to further pages of the same roster |
| `profile_regex` | links to individual profiles |
| `item`, `name`, `title`, `roster_office` | CSS selectors on the roster (optional; if `item` is None, names come from the profile-link text). All `title` matches are joined with ` | `. Roster title/office fill in when the profile isn't archived |
| `dept_address` | school address typed once, if profiles don't give it |
| `profile` | dict of CSS selectors on profile pages: `name, rank, bio, interests, keywords, office, address` (unused for Law; see `extractor`) |
| `extractor` | name of a function in `EXTRACTORS` that reads a profile page's structure; overrides `profile`. Law: `law_notes_directory_card` (2005), `law_fhp_2015` (2015) |

### 5.3 How each step works
- **discover**: (1) finds the archived homepage closest to the target. If the exact homepage capture isn't a normal page, `resolve_redirect()` lists every capture with its status in `homepage_captures_<year>.csv`, follows the closest **redirect**, or uses a **revisit** record. Writes `homepage_links_<year>.csv` (faculty links on that homepage). (2) Searches the CDX index with a **prefix** query on `www.law.virginia.edu/` filtered to URLs containing "faculty", limited to 2,000 results, 3-minute timeout. Writes `discover_<year>.csv`. Failures are caught and reported, not fatal.
- **fetch**: CDX lookup for the closest capture of each URL within the window, then downloads the raw page (`/web/<ts>id_/<url>`, no Wayback toolbar), cached in `wayback_law/cache/`. Follows `<frame>`/`<iframe>` sources (skipping news/menu/banner frames), `pagination_regex` links, and `profile_regex` links. Profile fallbacks when the exact URL isn't archived: (a) the other capitalization of `Faculty.nsf`/`faculty.nsf`; (b) `notes_fallback()`, a one-time prefix index of every archived page in the `.nsf` database, matched by Lotus Notes **document ID**. Writes `manifest_<year>.json` (role, url, timestamp, days_from_target, cache file, status). Warns if no links match `profile_regex`.
- **inspect**: for each roster, the most common CSS classes, the **most common link patterns** (long hex IDs → `<ID>`, numbers → `<N>`) with an example, and the first lines of text; for one sample profile, classes and headings/labels. Use it to set `profile_regex` and then the `profile` selectors.
- **parse**: roster entries via `item` selectors or profile-link text (links with empty text are skipped); profiles matched to roster links with a loose URL key (case-insensitive, `:80` stripped); profile fields via the year's `extractor` if set, else `profile` selectors, with office from a selector or a regex. Titles split on `<br>` are joined with ` | `; ORCID / Google Scholar / SSRN found automatically from links. Writes `faculty_<year>.csv` (person-year), `people.csv` (person table seed with name variants and identifiers), `changelog.csv` (roster URL per year, change flag, snapshot distance, coverage). Prints field coverage by missingness code.
- **llm-prep**: strips scripts/nav/styles, keeps hrefs, writes `llm/<year>/*.html` and `llm/PROMPT.txt` (fixed JSON schema; copy bios verbatim; `null` instead of guessing; keywords only if shown on the page).

### 5.4 Wayback Machine lessons (apply to any school)
- **Domain-wide CDX queries time out (HTTP 504)** on a site this size. Use `matchType=prefix` on a path, add `limit`, and catch errors.
- **Homepage captures may be redirects or revisits**, not status-200 pages. Check `homepage_captures_<year>.csv`.
- **Revisit records** (status `-`) point to an identical earlier copy; the Wayback Machine serves them normally.
- **Path capitalization matters** to the Archive (`Faculty.nsf` ≠ `faculty.nsf`).
- **The Archive may record a URL with `:80` in the host** (`www.law.virginia.edu:80/...`). Normalize the URL before comparing it with roster links.
- **`inspect` class counts aren't enough.** The useful classes (`fac_sidebar`, `titlepage`, `faculty_body`) were below its top-25 cut-off. Read the raw HTML of one profile before deciding a page has no structure.
- **Framesets**: clicking inside a frame doesn't change the address bar. To get the real page, right-click inside the frame → "Open Frame in New Tab".
- **Deep pages are archived less often** than rosters; expect wider windows and `not_archived` profiles.
- **The site-wide index search in `discover` failed again for 2025** (`ChunkedEncodingError`). A prefix query on the faculty path (`www.law.virginia.edu/faculty`, ±60 days) worked: 192 captures, 182 URLs, saved to `discover_2025.csv` by hand.
- **Filtered list pages are archived as separate URLs.** Drupal directory filters (`?faculty_type=521`) are captured individually, so a specific roster can be archived even when the unfiltered page isn't.

### 5.5 Lotus Notes cheat sheet (Law site, ~2000–2015)
The Law site served faculty pages from a Lotus Notes database, `lawweb/faculty.nsf` (also `Faculty.nsf`).
- `/db.nsf/<View>?OpenView` lists documents in a view. `&ExpandView` expands all categories; `&Expand=1` opens only the first; `&Start=N&Count=N` pages through long views.
- `/db.nsf/<viewID>/<docID>?OpenDocument` opens a document. **The same document is reachable through any view**, so the view part of a profile URL can differ between the roster's links and what the Archive captured.
- `/db.nsf/<View>/<key>` opens a document by key (e.g., `FHPbI/1140145`, `PrFMPbW/rjb6f`).

Views seen:

| View | What it is | Use |
|---|---|---|
| `DBN` | Law Directory, all by name (faculty + staff + offices) | Not a faculty roster |
| `FDBN` | **Faculty** Directory by Name | **2005 roster** |
| `ADBN` | another directory view (2015 nav "Directory") | not examined |
| `fhpmediasub` | Faculty Media Guide by subject (59 topics; people repeated) | Not a roster; **source of stated expertise keywords** |
| `PrFMPbW/<webid>` | media-guide profile by web ID | |
| `FHPbI/<number>` | faculty home page by ID | **2015 profiles** |

### 5.6 Law pilot: current state

**Homepages (`discover`):**
- 2005: `www.law.virginia.edu/` redirected to **`/home2002/html/index.htm`** (snapshot 20050804021610); 3 faculty links. 74 candidates in `discover_2005.csv`.
- 2015: only **revisit** captures in the window; used 20150729050737; 5 faculty links. `discover_2015.csv` hit the 2,000-row cap.

**Rosters chosen (by hand) and set in CONFIG:**

| Year | roster_url | Snapshot used | Notes |
|---|---|---|---|
| 2005 | `http://www.law.virginia.edu/lawweb/faculty.nsf/FDBN?OpenView&ExpandView` | **20060829194319** (379 days after target) | Faculty-only Notes view. No earlier capture within ±400 days. **Effectively a 2006 roster: compare with the 2006 ureg, not 2005.** Fallback for 2005: `DBN` (Nov 2005 capture) includes staff. |
| 2015 | `http://www.law.virginia.edu/html/faculty/resident.htm` | 20150811030108 (4 days) | Title: "Resident and Visiting Faculty, and Faculty From Other Disciplines at UVA" — broader than ureg's regular faculty; extra people will show as web-only. |

**Profile patterns:**
- 2005: `/lawweb/faculty.nsf/<32-hex viewID>/<32-hex docID>?OpenDocument` (78 links; roster links use view `e26cd1274935f294852566d6000372f3`). `pagination_regex`: `/faculty.nsf/F?DBN?OpenView&Start=…`.
- 2015: `/lawweb/[Ff]aculty.nsf/FHPbI/<number>` (125 links: 101 `Faculty.nsf`, 24 `faculty.nsf`).

**Fetch history.** The first fetch got 2005 profiles **0/78** at the exact URLs, and 2015 wasn't attempted because the pattern was wrong. Changes made after that:
- `notes_fallback()` added: looks up 2005 profiles by document ID across all views.
- 2005 `profile_window_days` = 400.
- 2015 `profile_regex` set to `FHPbI`; capitalization fallback added.

**Last fetch result (2026-11-19): complete for both years.**

| | 2005 (FDBN) | 2015 (resident.htm) |
|---|---|---|
| Unique profile links on roster | 78 | 121 (125 links; 4 repeated) |
| Fetched, status `ok` | 78 | 121 |
| Distinct pages / page contains the person's surname | 78 / 78 | 121 / 121 |
| Days from target | 72 at 360–383 (Sept 2006); 6 at ~74 (Oct 2005) | 114 within 30; 7 at 90–171 |

Checked by content hash (no duplicate pages) and by matching each roster name to its page. The manifest doesn't record *which* route found a page (exact URL, capitalization fallback, or `notes_fallback()`), so the document-index size and fallback usage weren't captured (§5.7).

**2005 is a mixed-year roster.** The 6 October 2005 profiles are Hurwitz, Kitch, Kordana, Nachbar, Robinson and Smith (page title "Directory Page for …"). The other 72 are from about September 2006 (page title "Faculty - University of Virginia School of Law"). Record the snapshot date per person-year rather than assuming 2006 for everyone.

**What the profile pages contain:**
- **2005: directory cards only.** Name, title(s), office, phone, fax, email, secretary/assistant, "last updated" date. **No bio, interests, or keywords.** There are two templates: Oct 2005 (`/home2002` layout) and 2006 (`div.content`). Both have the name in `<font size=4>`, the titles in the next bold `<font size=2>`, and a label table (label | spacer | value). On 77/78 cards "Office:" appears twice, and the **second is the assistant's**. **76 of 78 cards link to the person's 2005-era faculty home page** (`/lawweb/faculty.nsf/FHPbI/<id>`, e.g. Abraham = `FHPbI/1509`). Those pages are the likely source of 2005 bios and subjects (§5.8 step 5a). Barzuza and Garrett have no link.
- **2015: full profiles.** `div.fac_sidebar` holds `span.sectionhead` groups (CONTACT: email, phone, Room; ASSISTANT; **SUBJECTS**, the stated keywords) with `span.newsspaced` values. `div.faculty_body` holds the name (`span.titlepage`), the bold title block, italic degree lines ("J.D., Yale Law School, 1971"), and the bio after the last `div.line`.

**Last parse result (2026-11-19):** filled / `not_present` / `not_applicable`

| Field | 2005 (78) | 2015 (121) |
|---|---|---|
| rank (full title text) | 78 / 0 / 0 | 121 / 0 / 0 |
| bio | 0 / 78 / 0 | 121 / 0 / 0 |
| keywords (stated SUBJECTS) | 0 / 78 / 0 | 84 / 37 / 0 |
| research_interests | 0 / 78 / 0 | 0 / 121 / 0 (no separate field on the pages) |
| office_number | 78 / 0 / 0 | 103 / 18 / 0 |
| dept_address | 0 / 78 / 0 | 0 / 121 / 0 (set `dept_address` in CONFIG by hand) |
| ORCID / Scholar | not_applicable | 0 / 121 / 0 |
| SSRN | 0 / 78 / 0 | 1 / 120 / 0 (Michael D. Gilbert) |

- All 18 profiles in 2015 without an office are visiting or other-school faculty with no Law room (e.g. Craver, Saltzburg, Gledhill, Bernheim, Cushman). The blank is real.
- `rank` holds the full title text, with multiple titles separated by ` | ` (e.g. "Professor of Law | Horace W. Goldsmith Research Professor"). An ureg-style rank (Professor / Associate / Lecturer, General Faculty …) still needs to be derived from it, in the matcher or a later step.
- 2015 bios end with the "Scholarship Profile: …" line where the page has one. Degrees are on the page but not yet saved (there's no field for them).
- `people.csv`: 188 name keys across 2005, 2015 and 2025 (not yet reviewed).

### 5.7 Known issues in the scraper
- ~~Names from link text.~~ **Resolved:** the `name` column now comes from the profile page, in "First Middle Last" form with whitespace normalized (0 surname-first names in 2005). Roster link text is used only if the profile has no name.
- ~~Rank not extracted~~, ~~profile selectors all None~~, ~~2005 office takes the assistant's~~: **resolved** by the per-year extractors (2026-11-19).
- ~~Empty link text on the 2015 roster~~: not a bug. `roster_entries()` already skips links with no text (Laycock is parsed from his third link).
- **Fixed 2026-11-19: 3 profiles not matched in 2015** (Deeks, Doran, Ryan). The manifest stored the Archive's URL with `:80`, so the exact-string lookup failed. `parse` now uses a normalized key.
- **One name per page**: `parse` de-duplicates by lowercased name only.
- **`fetch` stores the Archive's URL in the manifest** (sometimes with `:80`), not the requested URL. Storing both would be cleaner.
- **The manifest doesn't record how each page was found** (exact URL / capitalization fallback / `notes_fallback()`). Add a `found_via` field so the methods write-up can report fallback rates.
- ~~The 2015 page includes visiting and other-school faculty; the page sections should be used to tag them.~~ **Done 2026-12-08**: `scope` column (§5.14).
- `notes_fallback()` runs one prefix query on the whole `.nsf` database; it may hit 504s. If it does, narrow the window or query by view.
- The script name says "law" but nearly everything is generic; school-specific values live only in `DOMAIN`, `HOMEPAGE`, `OUT`, and `CONFIG`. A refactor could move these into a per-school config file.

### 5.8 Next steps (in order)
1. ~~Run `fetch --year 2005 --year 2015`.~~ **Done 2026-11-19:** 78/78 and 121/121 (§5.6).
2. ~~If 2005 is still 0, check by hand.~~ Not needed.
3. ~~Run `inspect`; set profile selectors.~~ **Done 2026-11-19.** `inspect` found no usable classes in its top 25, so structure-based extractors were written instead (§5.2, §5.6).
4. ~~Run `parse`.~~ **Done 2026-11-19.** Coverage is in §5.6.
5a. **Optional: 2005 bios.** Fetch the 76 linked 2005-era home pages (`FHPbI/<id>`, about Aug 2005–Sept 2006), write an extractor for them, and fill bio/keywords for 2005. This needs network access (`USER_AGENT` now has a contact).
5. ~~Write the matcher.~~ **Done 2026-11-19** (§5.9). The 4 review pairs were provisionally accepted (verify later).
6. Use `fhpmediasub` (2015) as a stated-keywords source: topic → faculty.
7. ~~Law 2025.~~ **Done 2026-11-19** (§5.10).
8. ✅ **Python vs. LLM comparison** (§5.13). Done for Law 2026-12-08: the LLM was right on 300/300 field values; Python on 277/300 before fixes, 300/300 after. Repeat with the second school.
9. **Law 2016–2024.** 🟡 2016–2019 and 2022 done (§5.11); the site switched to Drupal between Aug 2016 and Aug 2017. 2020, 2021, 2023, 2024 done (§5.12). Link people across years by the profile number (§5.10).

### 5.9 Matcher: `match_web_ureg.py`
**General procedure.** For each school-year, pair the website roster with the Registrar roster one-to-one. Label everyone `both` / `web_only` / `ureg_only` and give a reason for every unmatched person. Report agreement at several scopes, because the two sources define "faculty" differently.

**Usage**
```
python match_web_ureg.py                                   # Law: web 2005 -> ureg 2006, web 2015 -> ureg 2015
python match_web_ureg.py --pair 2015:2015 --review-threshold 0.75
```
Standard library only. `difflib` is used instead of `rapidfuzz`, which isn't installed.

**Stages** (in order; each ureg person is used at most once):
1. **manual**: decisions in `match_decisions.csv` (always win).
2. **exact**: identical normalized name. Normalization: lowercase, accents and punctuation removed, Jr./III and honorifics dropped, surname-first flipped.
3. **relaxed**: same surname (hyphens ignored) and same first or given name, or a nickname from the built-in table (Doug/Douglas, Rich/Richard, Chris/Christopher …). Middle initials must not conflict, and the candidate must be the only one.
4. **review** (never accepted automatically): same surname with a different first name, a conflicting middle initial, initials only, several candidates, or a surname spelled differently (difflib ratio ≥ `--review-threshold`, default 0.80) with agreeing first names. These stay unmatched until you write `match` / `no_match` in `match_decisions.csv`. Decided rows are kept across runs.

**Reasons for unmatched people** (checked in this order): *web_only*: in ureg that year under another school → "visiting" in title → another institution in title → another UVA school/discipline in title → in Law ureg only in later years (new hire) / only earlier years (left, or dropped) → unexplained. *ureg_only*: adjunct / retired-emeritus / administration / lecturer-research → last in ureg this year (departed) → unexplained.

**Outputs** (`wayback_law/match/`): `match_<webyear>.csv` (one row per person: status, method, score, reason, both names, web title, ureg rank/type/core flag/department, profile link), `match_summary.csv`, `match_decisions.csv`.

**Law results (2026-11-19, all 4 review pairs provisionally accepted):**

| | web 2005 ↔ ureg 2006 | web 2015 ↔ ureg 2015 |
|---|---|---|
| Website people / ureg people | 78 / 160 | 121 / 102 |
| Matched (exact + relaxed + manual) | 65 (53 + 9 + 3) | 87 (74 + 12 + 1) |
| **ureg regular faculty found on website** | **64/70 = 91.4%** | **85/87 = 97.7%** |
| ureg `core_suggested=yes` found on website | 64/140 = 45.7% (includes 70 adjuncts) | 87/90 = 96.7% |
| ureg all listed found on website | 65/160 = 40.6% | 87/102 = 85.3% |
| Website Law faculty found in ureg (excludes visiting / other-school / other-institution) | 83.3% | 92.6% |

Before manual review: 87.1% / 96.6% regular faculty found (exact + relaxed only).

All 21 relaxed matches were checked by hand and are correct.

**What explains the gaps:**
- **2005/06.** 12 web-only people are **new hires**: on the Aug 2006 website, but first in the ureg in 2007 (Bagley, Harmon, Heytens, Mitchell, Oliar, Brown-Nagin …). The 2006–07 Record was compiled before they arrived. On the ureg side, 70 adjuncts aren't on the website's resident list, plus 11 retired/emeritus, 8 administration, and 4 who left before the snapshot (Malani, the Triantises, Brooks). Unexplained: Kent Olson (web; librarian), McCurdy and Broome (ureg; joint appointments with History/Commerce).
- **2015.** The website roster is broader than Law faculty. 12 are from **other institutions** (Münster, Sydney, Paris 2, GWU, LSE …), 3 are from other UVA departments, and 12 are listed in the 2015 ureg under **another school** (mostly A&S; Bonnie under Batten, Cornell under Education). 3 were in earlier Law ureg years only (Hurwitz, Buck, Schwartzman to 2014). The 12 ureg-only are almost all administration. Unexplained: Givens, Evans, Ware, Murrie (web); Block, Karen Moran (ureg).
- **Implication for 2016+:** a website roster of resident faculty matches regular ureg faculty at about 97% in 2015. Visiting and other-school people need to be filtered out using the title text (or the page sections).

**Review pairs: all 4 accepted as matches provisionally (2026-11-19)**, noted "provisional … verify" in `match_decisions.csv`: Kerry / Karen Abrams (2006 and 2015; check which is her legal name); Margaret Foster Riley / Margaret V. W. Riley; Robert Nelson Sayler / Robert N. Saylor (2006 ureg spelling; the 2015 ureg has "Sayler"). To reverse one, change its `decision` to `no_match` and rerun.

**Known limits (matcher):** fuzzy scoring is surname-only, so a person whose surname changed won't be suggested. The reason text is rule-based (title regexes) and can be wrong for joint appointments (e.g. Murrie's title names both Medicine and an "Institute of Law").

### 5.10 Law 2025 (no Registrar data)
**General procedure for years after the ureg stops (2016+).** Find the roster from the archived homepage, then narrow the archive-index search to the faculty path. Pick the roster whose scope is closest to "regular faculty" and log that choice. With no ureg to check against, the 2015 agreement (§5.9) is the calibration, and the site's own faculty-type labels define scope.

**Discovery (2026-11-19).**
- Homepage 20250813105556 links to `/faculty`, `/faculty/directory`, `/scholarship`.
- The site-wide index search failed (§5.4). A prefix search on `www.law.virginia.edu/faculty` found 182 URLs: `/faculty/profile/` (62), `/faculty/adjunct-profile/` (69), `/faculty/directory/…` (47).
- The site is **Drupal**. `/faculty/directory/faculty` is filtered by `faculty_type`: **521 Resident Faculty**, 6506 Visiting, 6501 University Faculty From Other Disciplines, 11676 Other Scholars, 171 Adjunct, 6476 Emeritus. There's also an `expertise` filter. The unfiltered `/faculty/directory` is a departments page, not a roster.

**Roster chosen:** `https://www.law.virginia.edu/faculty/directory/faculty?faculty_type=521` (Resident Faculty), snapshot **20250524222938 (83 days before target; no closer capture within ±120 days)**. It's one page with 104 people and no paging: 103 link to `/faculty/profile/…`, and Xiao Wang links to the short URL `/wang`. Visiting, Other Disciplines and Other Scholars are separate archived pages and are **not included**. The 2015 roster (`resident.htm`) mixed all of these, so 2025 is narrower by design and closer to ureg "regular faculty" (decision #25).

**Profiles:** `/faculty/profile/<UVA computing ID>/<number>`. **The number is the old Lotus Notes `FHPbI` ID** (Deeks = 2378410 in both 2015 and 2025), so it's a stable person key across the site change.

**Fetch (re-run 2026-12-01 with `/wang` added to `profile_regex`):** 101/104 profiles archived (median 58 days from target; range 10–149). Wang = 20250711133032 (35 days). Not archived within ±180 days: McShane, Schragger, Shin. Their name, titles and room come from the roster card. The re-run changed no other row: every other profile kept the same snapshot.

**Extractor `law_drupal_2025`** (standard Drupal field classes):

| Field | Source |
|---|---|
| name | `h1.page-title` |
| rank (titles, ` | `-separated) | `.field--name-field-position-title .field__item` |
| office | `.field--name-field-office` (Room) |
| keywords | `.field--name-field-bio-expertise li` (stated **Expertise** list) |
| bio | `.field--name-body` inside the Biography tab (`div[id$='-bio']`); the page's other three body fields are footer blocks |
| dept_address | footer contact block: "580 Massie Road Charlottesville, VA 22903" |
| ORCID | "ORCID Author Profile" link (always the person's own; 1 per page when present) |
| SSRN | only author-page links count. Most SSRN links on profiles are individual papers ("More") and are ignored |

Also on the page but not saved yet: Education (degree, school, year), Affiliations (centers/programs), Current Courses, Publications, email, phone, assistant.

**Parse result (104 rows, 2026-12-01):** rank 104; bio 100 (+1 not present: Josh Bowers; 3 not archived); keywords 101; office 101; dept_address 101; **ORCID 63**; Google Scholar 2; SSRN 3. Rows without an office: Jeffries, Robinson, Ryan (administrators).

**Cross-year link by profile number:** 63 people have the same profile number in 2015 and 2025. 63 of the 94 people treated as Law faculty in 2015 are still on the 2025 resident list. Name strings differ for some of these (Rachel A. Harmon / Rachel Harmon; John Monahan / John T. Monahan; Jr. punctuation), so link on the number, not the name.

**Known issues (2025):**
- ~~Xiao Wang's profile not fetched~~ **Fixed 2026-12-01.** His roster card links to `/wang`, so `profile_regex` now lists that URL explicitly: `(/faculty/profile/[a-z0-9]+/\d+|law\.virginia\.edu/wang)$`. The same page layout means the 2025 extractor works unchanged. **For other years:** check the roster for links that match neither pattern (short URLs can be added or removed year to year). Wang's URL has no profile number, so he can't be linked across years by number; use his name or computing ID.
- ~~Bios have a stray space before punctuation where the source had a link ("…Litigation Clinic .").~~ **Fixed 2026-12-08** in `_norm()` (§5.13).
- The 2025 ↔ 2015 comparison uses the profile number only. A proper person table (`people.csv` is still name-keyed) should take the number as its key where available.

### 5.11 Law 2016, 2019, 2022: finding the Lotus Notes → Drupal switch
**Approach.** Rather than run every year from 2016 to 2024, sample three years to find when the site changed, then fill the rest in groups that share a template. Each new year needs a person to choose its roster (decision #22), so sampling saves review time.

**Discovery (2026-12-01).**
- **2016: still Lotus Notes.** The homepage redirects to `/html/index.htm` (20160816064953) and links to `resident.htm`, `faculty.nsf/ADBN` and `fhpmediasub`, the same as 2015. The site-wide index search failed (`ChunkedEncodingError`).
- **2019 and 2022: Drupal 7** (`views-row-odd` markup), an older template than 2025's. Homepage links: `/faculty`, `/faculty/directory`, `/faculty/expertise` (Media Guide). The index search worked: 795 and 811 URLs.
- **2017 and 2018 are also Drupal 7**, so **the switch falls between Aug 2016 and Aug 2017.** In 2017 the homepage redirects to **`content.law.virginia.edu`** (20170822223516), and the Quick Guide and profiles are archived only under that host: Quick Guide 20170901033925 (17 days, 90 people); profiles captured Jun–Aug 2017. In 2018 the site is back on `www` (Quick Guide 20180709110316, 37 days, 88 people). The 2017 index search failed (`RetryError`); 2018's found 377 URLs.

**Rosters chosen:**

| Year | roster_url | Snapshot | Scope |
|---|---|---|---|
| 2016 | `http://www.law.virginia.edu/html/faculty/resident.htm` | 20160814123013 (1 day) | Same page as 2015: resident + visiting + other-school faculty (broader than 2019+) |
| 2017 | `http://content.law.virginia.edu/faculty/resident-quick-guide` | 20170901033925 (17 days) | Resident faculty only; archived only under the `content.` host |
| 2018 | `https://www.law.virginia.edu/faculty/resident-quick-guide` | 20180709110316 (37 days) | Resident faculty only |
| 2019 | `https://www.law.virginia.edu/faculty/resident-quick-guide` | 20190718003252 (28 days) | **Resident faculty only** ("Quick Guide to Resident Faculty") |
| 2022 | same | 20220928055030 (44 days) | Resident faculty only |

**Why the Quick Guide (decision #26).** The 2025 roster's filter page (`?faculty_type=521`) isn't archived within ±120 days in 2019 or 2022. The unfiltered `/faculty/directory/faculty` lists 105 (2019) and 122 (2022) `/faculty/profile/` links plus about 200 adjunct links, and its cards carry no type label. Compared by profile number, the directory equals the Quick Guide plus 19 **emeritus or senior** faculty each year (BeVier, Low, Martin, Caplin, Goetz, Henderson, …). The Quick Guide has all letters on one page, with each person linked twice (photo and name). Its counts (87 → 103) run straight into 2025's Resident filter (104).

**Settings.** 2016 reuses the 2015 `profile_regex` and extractor (`law_fhp_2015`). 2019 and 2022 use `profile_regex = /faculty/profile/[^/]+/[^/?#]+$` and a new extractor, **`law_drupal7_2019`**:

| Field | Source (Drupal 7) |
|---|---|
| name | `h1.title` |
| rank (titles, ` | `-separated) | first `.views-field-field-position-title` `li` (the block appears twice, always identical) |
| office | `.views-field-field-office-number` (label "Room" removed) |
| keywords | `.views-field-field-bio-expertise li` (stated Expertise) |
| bio | `div#biography` |
| dept_address | footer text "580 Massie Road Charlottesville, VA 22903" |
| ORCID | "ORCID Author Profile" link; **present from 2022, absent in 2019** |

Also on the 2019/2022 pages but not saved: education (degree / school / year fields), courses, media mentions, publications (2022), center affiliations (2022), HEIN profile link (2022).

**Fetch and parse results:**

| | 2016 | 2017 | 2018 | 2019 | 2022 |
|---|---|---|---|---|---|
| People on roster | 110 | 90 | 88 | 87 | 103 |
| Profiles archived | 96 (14 not archived) | 90 | 87 (1 not archived) | 86 (1 not archived) | 103 |
| Median days from target | 7 | 23 | 52 | 6 | 44 |
| bio | 96 | 90 | 87 | 86 | 103 |
| keywords | 78 | 89 | 86 | 85 | 103 |
| office | 88 | 88 | 85 | 83 | 101 |
| dept_address | 0 (not on page) | 90 | 87 | 86 | 103 |
| ORCID | 0 | 0 | 0 | 0 | 57 |
| SSRN | 1 | 3 | 3 | 3 | 1 |

**2016 profiles not archived within ±180 days (14):** Buck, Choi, Cohen, Leslie, McShane, Mitchell, Ware, Woolhandler, Duxbury, Goré, Saltzburg, Cornell, Halliday, Worrall. Checked 2026-12-03: none of the 14 pages has any capture after 2016-01-02 (the last captures are 226–533 days before the target, mostly Sep–Dec 2015). In a browser the Wayback Machine silently redirects to that 2015 capture, which is why the pages look complete. **Kept as `not_archived`; no window change and no fill from 2015 or 2017** (decision #28).

**Turnover by profile number** (a sanity check; not yet a person table):

| Years | People | Stayed | Left | New |
|---|---|---|---|---|
| 2015 → 2016 | 121 → 110 | 104 | 17 | 6 |
| 2016 → 2017 | 110 → 90 | 88 | 22 | 2 |
| 2017 → 2018 | 90 → 88 | 86 | 4 | 2 |
| 2018 → 2019 | 88 → 86 | 82 | 6 | 4 |
| 2019 → 2022 | 86 → 103 | 73 | 13 | 30 |
| 2022 → 2025 | 103 → 103 | 97 | 6 | 6 |

The 2016 → 2017 "left 22, new 2" is the **scope change** (2016 includes visiting and other-school faculty; 2017+ is resident only), not departures. From 2017 on, year-to-year change is a few people. Tag 2015 and 2016 rows by type, using the page sections or the matcher's reasons, before comparing counts across the switch. The 30 new people in 2019 → 2022 should be checked against the 2020 and 2021 rosters once they're fetched.

**Fixes made:** (1) `parse` matched no 2018 profiles at first (every field `not_present`): the roster is `https://` but the Archive recorded the profiles as `http://…:80`. The URL comparison now ignores the scheme as well as `:80`/`:443` and letter case; other years' outputs are byte-identical. (2) Roster names read from link text are now whitespace-normalized. The old Lotus Notes pages wrap names across lines ("Douglas\n L. Leslie"), which affected the 14 unarchived 2016 rows. Earlier years' outputs are unchanged.


### 5.12 Law 2020, 2021, 2023, 2024 (done)
**Discover (2026-12-03), finished.**

| Year | Homepage snapshot | Faculty links on homepage | Index search |
|---|---|---|---|
| 2020 | 20200807001813 | `/faculty`, `/faculty/directory`, `/faculty/expertise` ("Faculty Media Guide") | 383 URLs |
| 2021 | 20210819063251 | `/faculty`, `/faculty/directory`, `/faculty/expertise` | skipped (ChunkedEncodingError) |
| 2023 | 20230824143627 | `/faculty`, `/faculty/directory`, "Faculty Scholarship"; no Media Guide link | 194 URLs |
| 2024 | 20240814230042 | `/faculty`, `/faculty/directory`, `/scholarship` | 725 URLs |

**Roster check** (closest capture within ±120 days of 15 Aug):

| Year | Quick Guide (Drupal 7) | Resident filter `?faculty_type=521` (current template) | Used |
|---|---|---|---|
| 2020 | 20200928215159 (44 days), 90 people | none | Quick Guide, `law_drupal7_2019` |
| 2021 | 20210728032252 (18 days), 99 people | none | Quick Guide, `law_drupal7_2019` |
| 2023 | 20230606053523 (70 days), 104 people | 20230926023607 (42 days), 105 people | Resident filter, `law_drupal_auto` |
| 2024 | none | 20240817114457 (2 days), 107 people; has the `/wang` link | Resident filter, `law_drupal_2025` |

The template switch was between Jun and Sep 2023. For 2023 the Resident filter is used: it's closer and has the same definition as 2024–2025 (decision #27). 2023 profile captures may be on either template, so the new extractor `law_drupal_auto` picks by markup (`h1.page-title` = current, `h1.title` = Drupal 7). 2023 and 2024 copy every 2025 roster setting (URL, window, `profile_regex` with `/wang`, card selectors).

**Fetch + parse (2026-12-03).** All 12 years parsed together. Earlier years are unchanged (78, 121, 110, 90, 88, 87, 103, 104 rows); `people.csv` is still 196 people, because everyone in the four new years also appears in another year.

| | 2020 | 2021 | 2023 | 2024 |
|---|---|---|---|---|
| Rows | 90 | 99 | 106 (incl. 1 manual addition) | 108 |
| Profiles not archived | 0 | 0 | 2 (McShane, Moran) | 1 (Szeptycki) |
| Bio | 90 | 99 | 102 | 106 |
| Keywords | 89 | 98 | 103 | 106 |
| Office | 87 | 96 | 102 | 105 |
| ORCID | 0 | 0 | 65 | 65 |

- **2023 template mix:** 67 profiles on the current template, 36 on Drupal 7 (33 captured before July 2023), 2 not archived. Coverage is the same on both, so `law_drupal_auto` works. (Detection must use the `h1` element: the string "page-title" also appears in Drupal 7 pages.)
- **2019 → 2022 jump explained:** it's two hiring years, not a scope change. 2019→2020: 10 left (e.g. Ferzan, Peterson, Spencer, Brady, Matthew), 13 joined (e.g. Eichensehr, Re, Hwang, Stevenson, Solum, Cahn). 2020→2021: 1 left (Cannon), 10 joined (e.g. Citron, Gulati, Krawiec, Law, Ross, Milligan).
- **Turnover by profile number** (kept / left / joined): 17→18 86/4/2; 18→19 82/6/5; 19→20 77/10/13; 20→21 89/1/10; 21→22 94/5/9; 22→23 100/3/5; 23→24 104/1/4; 24→25 104/4/0.
- **The profile number isn't always stable:** Nelson Camilo Sánchez León is `ncs9m/221305` in 2019 and `ncs9m/2640878` from 2020, so he shows as both leaving and joining. On the Drupal sites (2017+) the computing ID in the URL (`ncs9m`) is a better person key; use number or computing ID when linking years.
- Josh Bowers has no bio in 2023–2025 (`not_present`, as in 2025).

**Person key (2026-12-03).** `people.csv` now links rows when they share any of: normalized name, computing ID, profile number or ORCID (decision #29). New columns: `computing_id`, `profile_number`, `review_note`. 196 → **192 people**; the faculty CSVs are unchanged.
- 4 merges of name variants: Gulati (G. Mitu / Mitu), Monahan (John / John T.), Harmon (Rachel / Rachel A.), Goluboff (Risa / Risa L.).
- Coverage: 131 people have a computing ID (everyone from 2017 on), 169 a profile number, 22 only a name (2005-only people, whose Notes links carry no ID).
- 7 flagged in `review_note`, all checked and the same person: the 4 above; Sánchez León (profile number changed); Oliar (`do2n` / `doliar`) and Ryan (`jer6p` / `jryan`), whose URL slug changed while the profile number stayed the same.
- Magill's Drupal URL ends in the computing ID instead of a number (`/profile/mem2a/mem2a`); handled.

**Review of `people.csv` (2026-12-03).** No false splits among the 22 name-only (2005) people; shared surnames (Ryan, Mahoney, Cushman, Robinson, Smith) are correctly separate people. Five people with gaps in their years were checked by hand and confirmed: Ryan (2005, 2019–25), Magill (2005, 2019–21), Moran (2005, 2023–25), Szeptycki and McShane.
- **Szeptycki, 2023:** on every Quick Guide capture through 20230606 and on the Aug 2024 Resident filter, but on no Resident filter capture from Sep 2023 to Mar 2024 (probably filed under another faculty type for a while). Confirmed he didn't leave, so he is added to 2023 with the new `roster_additions` setting (decision #30). His 2023 row comes from his profile captured 20230619 (57 days); `method` says "manual addition".
- **McShane, 2022:** on the Quick Guide Jan–Jun 2022, missing Sep 2022–Jun 2023 (4 captures), back on the Resident filter Sep 2023. Whether she was on the faculty in 2022 is **unknown**; left as a gap (no 2022 row).

**Next:** review the rest of `people.csv` by hand (same-name different-people cases would merge silently, though none were seen); then the other candidates in §1 (2005 bios, `fhpmediasub` keywords, Python vs. LLM).

### 5.13 Python vs. LLM comparison (step 8, done for Law)
**Question:** can one general LLM extraction step replace the per-template Python extractors when the other schools are added? The answer decides how much custom code each new school needs.

**Design (`llm_compare.py`):**
- **Sample:** 30 Law profiles with an archived page, fixed seed, distinct people, spread across years. By template: 2005 Notes directory cards 4, 2015–16 faculty home pages 7, Drupal 7 (2017–2023) 10, current template (2023–2025) 9. Forced edge cases: Bowers (no bio), Wang (`/wang` page), one 2023 profile on Drupal 7. List in `wayback_law/llm_compare/sample.csv`.
- **LLM input:** the same cached page, cleaned by `clean_page()` (now shared with `llm-prep`), with the footer kept, since the Drupal extractors read the address from it.
- **LLM call:** `claude-opus-5-5`, effort `low`, structured output with a fixed JSON schema (same 10 fields as the CSVs; titles, interests and keywords as lists); bios copied verbatim; `null` for anything not shown. Each answer is saved to `out/<id>.json` and never re-billed. Estimate: about 222k input + 45k output tokens = **about $1.80**.
- **Scoring:** field by field against `faculty_<year>.csv`. Text is compared after normalizing whitespace, quotes and the stray spaces before punctuation; bios agree at similarity ≥ 0.98; list fields as sets; ORCID/Scholar/SSRN by the ID, not the URL form.
- **Gold standard:** where Python and the LLM agree, both count as correct (spot-check a few). Where they disagree, decide by hand in `adjudicate.csv` (`python` / `llm` / `both` / `neither`); decisions are kept when `score` is rerun. `summary.csv` reports accuracy per field, overall and per template.

**Steps (chosen 2026-12-08: the LLM side is done in the Claude desktop chat, not the API):**
1. `python llm_compare.py export` → `wayback_law/llm_compare/llm_inputs.zip` (0.7 MB): `INSTRUCTIONS.md` (the same system prompt and JSON schema as the API run), `pages/s01–s30.txt` (the exact cleaned input), `raw/` (the 30 original pages), `scripts/`, `sample.csv`. The instructions tell the chat to extract by reading, **not by writing parsing code**, and not to look at the Python extractors or CSVs first.
2. Upload the zip to the chat; it returns `answers.jsonl` (one `{"id", "extracted"}` line per page).
3. `python llm_compare.py import answers.jsonl --model "<model shown in the chat>"` → `out/<id>.json` (each answer checked against the schema; bad lines are rejected with the reason; saved answers are kept unless `--overwrite`).
4. `python llm_compare.py score`; fill in `adjudicate.csv`; run `score` again.

The API route (`run`) is still in the script, if needed later. Differences from the API route to note in the write-up: no enforced JSON schema (checked on import instead), effort and model settings are whatever the chat uses, and the chat may have tools available.

The plan in §4 asks for profiles from two schools; this run is Law only. Repeat with the second school's pages when it is scraped.

**Result, round 1 (original Python; 2026-12-08).** LLM: Claude Opus 5.5 in the claude.ai desktop chat. Of 300 field values (30 profiles × 10 fields), 277 agreed and 23 disagreed; all 23 adjudicated by hand.

| Field | Python correct | LLM correct | What the disagreements were |
|---|---|---|---|
| bio | 21/30 | 30/30 | 8 Drupal 7 bios: Python appended the education list (otherwise word-for-word identical). 1 Python bug: Bowers (bio in `<div>`s followed by an empty `<p>`) |
| dept_address | 23/30 | 30/30 | 2015–16: address in the footer; the extractor didn't read it |
| keywords | 29/30 | 30/30 | 6 × 2015–16 stored as one comma sentence (same content, counted correct for both). 1 Python bug: Bamzai ("C omputer crime", first letter in its own `<span>`) |
| other 7 fields | 30/30 | 30/30 | none |

**The LLM made no errors on the 30 pages**, on all four templates, and copied every bio verbatim. Every disagreement was a Python bug, a field Python didn't read, or a format difference. Files: `llm_compare/round1_original_python/`.

**Fixes made from round 1** (all 12 years re-parsed; row counts unchanged; every changed value reviewed against a backup):
- **New `education` column** (decision #31): degrees as `"J.D., University of Chicago Law School, 1989 | A.B., Harvard University, 1985"`. 2015–16: the italic lines before the bio; Drupal 7: the education items inside `#biography` (removed from the bio); current template: `.paragraph--type--education-information`. Filled for every archived profile from 2015 on except 2 pages that list none (Oestmann, Wittreck 2015); 2005 cards have none (`not_present`).
- **Bios:** education removed from 568 Drupal 7 bios. 19 bios that were missing or only the education list now have the real bio (Bowers 2019–25, Magill 2019, and others). 2015–16 bios are rebuilt from the page's inline pieces, which fixes words split across tags ("Quinni piac" → "Quinnipiac", "M ü nster" → "Münster") and lines that began with punctuation. One case follows the source exactly: Kordana 2015 "theYale" (the HTML has no space).
- **`_norm()`** removes the stray spaces left when joining inline tags: after "(" and before ) , . ; : ! ? (about 300 bios).
- **Keywords:** 2015–16 split into lists (commas inside parentheses kept; a final "and"/"or" dropped); keywords whose first letter is in its own `<span>` are joined without a space (Bamzai 2017–23).
- **dept_address** for 2015–16 from the footer (now 121/121 and 96/96 with an archived profile).

**Result, round 2 (fixed Python).** All 300 field values agree. Files: `llm_compare/round2_fixed_python/`.

**What it means for the next schools:** an LLM step matched or beat hand-written extractors on every field and every template, with no per-template code. A reasonable workflow for a new school is LLM extraction first, with Python extractors only where volume or cost calls for them, and this comparison (`sample` → `export`/`run` → `score`) used to check either one. Caveats: agreements are assumed correct (a shared error wouldn't show); Law only (§4 asks for two schools); chat, not API, so no enforced schema and unknown effort; it isn't known whether the chat read the pages or wrote code; `education` was not part of the comparison.

### 5.14 Scope tags (2026-12-08)
Every row of `faculty_<year>.csv` now has `scope` (`resident` / `visiting` / `other_discipline`) and `scope_source` (where the tag came from). No LLM needed: it comes from the roster itself.

| Years | Roster | Rule |
|---|---|---|
| 2005 | Faculty directory (FDBN) | Whole page = resident (no visiting or other-discipline section; no visiting titles) |
| 2015–16 | `resident.htm` | The `<h3>` section above each link: "Resident Faculty", "Visiting Faculty", "University Faculty From Other Disciplines" (`roster_sections` in `CONFIG`) |
| 2017–22 | Quick Guide to Resident Faculty | Whole page = resident (`roster_scope`) |
| 2023–25 | Resident filter (`faculty_type=521`) | Whole page = resident; Szeptycki's manual addition = resident (from the Quick Guide) |

The three 2015–16 sections are the same categories as the later site's filter (521 Resident, 6506 Visiting, 6501 Other Disciplines), so `scope = resident` is the consistent series for every year.

| | 2015 | 2016 |
|---|---|---|
| resident | 91 | 93 |
| visiting | 12 (e.g. Duxbury, Goré, Saltzburg, Cooper, Craver, Barry Cushman) | 6 |
| other_discipline | 18 (e.g. Cornell, Halliday, Worrall, Gies, Simmons, Vaidhyanathan) | 11 |

- **2016 → 2017 is not a drop in faculty:** counting resident only, 5 left (Lowe, Ford, Sayler, Balnave, White) and 2 joined (Shin, Matthew), in line with later years. The 22 who "left" on all rows were mostly the visiting and other-discipline listings.
- No 2015–16 visiting or other-discipline person appears on a later resident roster.
- Of the 14 profiles not archived in 2016, 6 are visiting or other-discipline (Duxbury, Goré, Saltzburg, Cornell, Halliday, Worrall) and 8 are resident (Buck, Choi, Cohen, Leslie, McShane, Mitchell, Ware, Woolhandler).
- Not yet used by `match_web_ureg.py`, which still finds visiting/other-school people from titles; it could read `scope` instead.

### 5.15 2006 roster vs. the "2005" directory (2026-12-10; task 3 setup)
The web "2005" data is the faculty directory captured **20060829** (nothing was archived in 2005). It was compared with the 2006 `resident.htm` captured **20060820** (same page as 2007–2016).

**Two roster-reading problems found on the 2006 page (fixed in `CONFIG` for 2006–2014; 2015–16 output unchanged):**
- **Profile IDs are hexadecimal** (`FHPbI/1509`, `FHPbI/B561`, `FHPbI/A398`); 2015's pattern accepted digits only.
- **A second profile view:** 29 people are linked as `PrFHPbW/<computing ID>` (e.g. `PrFHPbW/tjh9j` = Heytens), mostly new hires, general faculty and visitors. By 2010 every link is `FHPbI`. These pages are probably a different template; check after fetch.
- **Side-by-side section headings:** "Resident Faculty" over columns 1–2 and "Visiting Faculty" over column 3 of a table. Scope is now read by column (`scopes_on()` in `parse_year`).

**Result: the two rosters list the same resident faculty.**

| | resident.htm 20060820 | directory 20060829 |
|---|---|---|
| People | 122: 76 resident, 37 visiting, 9 other discipline | 78 |
| Resident faculty | 76 | the same 76 (Sprigman as "Christopher" / "Chris") |
| Only on this roster | 37 visiting, 9 other discipline | Henderson (emeritus), Olson (law librarian) |

- The directory is a resident-only list, consistent with `scope = resident` for it (§5.14).
- The 12 people who were "web only" against ureg 2006 (new hires Bagley, Harmon, Heytens, Mitchell, Oliar, Brown-Nagin …) are on both 2006 rosters, so both describe the 2006–07 year after the fall hires.
- The directory adds office numbers (its cards); resident.htm adds visitors, other-discipline faculty, scope and links to the faculty home pages (bios). **Done (decision #33):** the directory data is now `faculty_2006_directory.csv` (year 2006), and resident.htm is the 2006 roster. The matcher pairs `2006_directory` with ureg 2006 (results identical, 3 decisions relabelled); `llm_compare.py` reads the new file (still 300/300).

### 5.16 Combined Law person-year table: `build_law_panel.py` (2026-12-10; task 4)
One row per person per academic year, 2005–2025, from the Registrar (2005–2015), the website rosters (`faculty_<year>.csv`) and the 2006 directory. It reads files only; rerun it after any parse or matcher run.

**Linking (union of records that share any of these):**
- the same normalized full name (accents, punctuation, titles, Jr./III ignored);
- website IDs: computing ID, profile number (the 7-digit Lotus Notes `FHPbI` numbers are the same numbers Drupal kept), hex `FHPbI` IDs, ORCID;
- the matcher's `both` pairs (exact, relaxed, hand decisions);
- the same first + last name with compatible middle names, only if the two never appear in the same source-year (decision #35).

**`person_id`:** `LAW-<computing id>` (125 people), else `LAW-num<profile number>` (45), else `LAW-<name>` (146, mostly Registrar-only adjuncts before 2015). Ids are readable but **not guaranteed stable** when new years add identifiers; for example, a Registrar-only person gets a computing ID once their 2006–2014 profile link is parsed.

**Checks on the current data:** one row per person-year. No person has two listings in one source-year. The `both` counts equal the matcher's (2006: 65, 2015: 87).

**Review notes** in `law_people.csv`, 30 people. **All 30 were reviewed by hand (2026-12-10) and confirmed as the same person.**
- **24 "name differs across listings":** middle initials and short forms (Rich / Richard Hynes, Doug / Douglas Ford, G. Mitu / Mitu Gulati), linked by ID or matcher. Worth a look: **Karen / Kerry Abrams** (`kla6t`; the Registrar has "Karen" in some years) and **Margaret Foster Riley / Margaret V. W. Riley** (`mf9c`). Both are linked by the matcher or ID and look like the same person.
- **6 "linked by first + last name":**

| person_id | Names | Registrar | Website |
|---|---|---|---|
| LAW-akb6v | Andrew K. Block, Jr. / Andrew Block | 2005–06, 2010–15 | 2020–25 |
| LAW-num1231688 | Graeme Cooper / Graeme S. Cooper | 2005–06 | 2015–16 |
| LAW-num1517188 | Jessica K. Lowe / Jessica Lowe | 2012–15 | 2015–16 |
| LAW-ls9u | Leon F. Szeptycki / Leon Szeptycki | 2007–12 | 2006, 2020–25 |
| LAW-mg5cm | Michael D. Gilbert / Michael Gilbert | 2009–15 | 2015–25 |
| LAW-thomas-massaro | Thomas Massaro / Thomas A. Massaro | 2005–07 | none |

- **Profile slugs:** early Drupal URLs used nicknames for two people (`doliar` → `do2n`, `jryan` → `jer6p`; same profile numbers). They are kept in `other_slugs`, not as computing IDs. Bare initials (`ewk`, `pbs`) are old-style computing IDs.

**Counts (`panel_counts.csv`):** 2006 has 173 people: 160 Registrar, 78 directory, 65 both. The 2006 resident.htm roster is added after task 3. 2007–2014 are Registrar only until task 3. In 2015, 136 people: 102 Registrar, 121 website, 87 both, 91 resident. Each year 2016–2025 has 87–110 website-only people.

**Open:** `ever_resident` and the 2006 directory's 78 "resident" include Henderson (emeritus) and Olson (librarian). Inclusion stays a §9 filtering decision.

### 5.17 Law 2006–2014: fetch, templates, parse, match (2026-12-11; task 3)
**Fetch.** `resident.htm` for each year (captures within 120 days of Aug 15) and every linked profile. The run stopped once on Wayback 503 errors in 2012. Retries now back off for up to ~10 minutes (`make_session`), and the rerun resumed from the cache.

| Year | Roster capture | Profiles linked | Archived | Rows parsed | Resident / visiting / other |
|---|---|---|---|---|---|
| 2006 | 20060820 | 122 | 122 | 122 | 76 / 37 / 9 |
| 2007 | 20070824 | 122 | 120 | 121 | 77 / 35 / 9 |
| 2008 | 20080915 | 131 | 89 | 128 | 83 / 30 / 15 |
| 2009 | 20090819 | 131 | 69 | 127 | 87 / 24 / 16 |
| 2010 | 20100531 | 121 | 104 | 117 | 86 / 17 / 14 |
| 2011 | 20110903 | 121 | 49 | 117 | 90 / 16 / 11 |
| 2012 | 20120902 | 112 | 100 | 109 | 86 / 12 / 11 |
| 2013 | 20130819 | 120 | 116 | 119 | 86 / 17 / 16 |
| 2014 | 20140923 | 114 | 94 | 113 | 88 / 10 / 15 |

Every roster was archived, so every person-year has name, scope and link. Profile coverage is thin in 2008, 2009 and 2011: those rows have `bio` etc. = `not_archived` (time windows unchanged, decision #28).

**Profile templates (fingerprinted from the cache).** FHPbI and PrFHPbW pages share the template of their era.

| Template | Captures | Marks | Extractor |
|---|---|---|---|
| Table | 2006 – 2011 | `div.content` two-cell table; left cell labels (E-Mail, Phone, Office, Fax, Secretary/Assistant, Subjects), right cell name, titles, degrees, bio between dividers. Name in `<font size=5>` (2006–07), `span.facultyhed` (2008), `span.titlepage` (2009–10); divider an image (2006) then `div.line` | `law_fhp_table` (new) |
| Sidebar | 2011 – 2016 | `div.faculty_body`; contact block in `div.sidebar_left` (2011) or `div.fac_sidebar` (2012+) | `law_fhp_2015` (now also reads the 2011 sidebar) |

`law_fhp_auto` picks per page (2011–12 captures can be either). The bio-rebuilding code is now one helper (`bio_after`) for both. 2015 and 2016 output is unchanged (checked field by field). Extracted from archived profiles: name, rank and bio 100%, education 97–100%, office 85–97%, subjects 60–80% (some pages list none). Odd pages: one 2008 capture is a "page not found" redirect (FHPbI/A481), and one 2011 page (Verdier) closes the body div before the bio (handled).

**Roster notes.**
- 2009 adds a "Short-Course Faculty" section (21 people), mapped to `visiting` (decision #36).
- The 2009 roster links Timothy J. McEvoy to David A. Martin's profile (FHPbI/1187875; not archived that year, so no wrong data). The panel ignores such shared IDs (decision #37).
- Some PrFHPbW links use nicknames (`tmcevoy`, `sprakash`, `ggeis`, `rhynes`); the panel treats them as `other_slugs`, not computing IDs.

**Match to the Registrar** (`match_web_ureg.py --pair 2006:2006 … --pair 2015:2015`, plus the 2006 directory):

| Web | 2006 dir | 2006 | 2007 | 2008 | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Both | 65 | 79 | 76 | 76 | 89 | 88 | 92 | 85 | 85 | 86 | 87 |
| Ureg regular faculty on web | 91% | 94% | 100% | 99% | 100% | 94% | 100% | 97% | 99% | 96% | 98% |

15 review pairs were decided in `match_decisions.csv`: Abrams (Kerry/Karen, 9 years), Riley and Sayler (confirmed by the user); Lord Gordon Slynn and Tuzmukhamedov/Tuzmukhamedor (a Registrar misspelling) as matches; Jim/Kevin Donovan and James E./Karoline Ryan as no match. The last four were decided by Claude and are marked "check" in `note`.

**Panel** (rebuilt): 2,566 person-years, 381 people. 16 people have new review notes, all name variants of one person (e.g. Sarah Stewart / Sarah Stewart Ware, Zahr S. Stauffer / Zahr Said, Roger Hood / "Roger Hood, CBE, QC, DCL, FBA"); one new first + last name link (George Triantis, Registrar 2005–06, website 2008).

**LLM spot-check (in progress, 2026-12-11).** `llm_compare.py --round fhp_2006_14` has its own folder (`wayback_law/llm_compare/fhp_2006_14/`), years 2006–2014, and also scores `education` (11 fields). The sample has 30 profiles (seed 8): 6 table 2006, 14 table 2007–11, 10 sidebar 2011–14. It always includes Bagley 2006 (PrFHPbW view), Abrams 2011 (`sidebar_left` variant) and Verdier 2011 (bio outside the body div). The main round's sample is reproduced unchanged. Next: upload `llm_inputs.zip` to the chat, then `import` and `score`, and adjudicate.

---

## 6. Decisions log

| # | Decision | Reason |
|---|---|---|
| 1 | ureg is a **reference standard**, not perfect ground truth | Compiled before the year starts; scope differs from websites |
| 2 | Gather ureg pages by hand | Small number of catalogs; site blocks bots |
| 3 | Exclude Summer Records | No faculty listings |
| 4 | Redirecting catoids = not a catalog | They load the current catalog |
| 5 | One row per school, Graduate + Undergraduate combined; College + GSAS = Arts & Sciences | Same people in both |
| 6 | Coverage matrix at school level | Records list faculty by school |
| 7 | Years 2000–2026, academic start year | Project scope; Record labels |
| 8 | Drop the formal "department across time vs. year across departments" test | ureg is uniform within a year; websites change per school |
| 9 | ureg by catalog/year; websites by school across time | See #8 |
| 10 | Small Python vs. LLM comparison in Phase 2 | Tells replicators which fields can be scripted |
| 11 | Profiles get a wider Wayback window than rosters | Deep pages archived less often |
| 12 | Missingness codes `not_archived` / `not_present` / `not_applicable` | Distinguish gaps |
| 13 | Identifiers via a separate linkage step with match confidence | Rare on websites; Scholar has no API |
| 14 | Two tables: Person and Person-Year | Identifiers are person-level |
| 15 | Respect the ureg bot check | Deliberate block |
| 16 | Classify ureg lines by text, not HTML tags | Markup varies; text patterns stable |
| 17 | Rank from group headings | Many lines have no title |
| 18 | Keep every listing; collapse per person per school-year | People appear in several groups and both Records |
| 19 | Keep source typos as written | Correction belongs to linkage |
| 20 | `core_suggested` is a flag, not a filter | Inclusion decisions still open |
| 21 | Law web roster for "2005" is compared with the **2006** ureg | Earliest archived faculty-only roster is Aug 2006 |
| 22 | Roster pages are chosen by a person from `discover` candidates, and logged | Which page counts as "the faculty list" is a methods decision |
| 23 | Fuzzy and different-first-name matches are never accepted automatically; a person decides, and the decision is saved | Avoids silent false matches; decisions are auditable and survive reruns |
| 24 | Main agreement figure = ureg **regular** faculty found on the website; other scopes reported alongside | `core_suggested` includes adjuncts, which the Law website doesn't list |
| 25 | Law 2025 roster = the site's **Resident Faculty** filter only (visiting / other disciplines / other scholars excluded) | Closest in scope to ureg regular faculty; the site labels faculty type itself. Other types can be added as separate rosters later |
| 26 | Law 2017–2022 roster (2020, 2021 included) = the **Quick Guide to Resident Faculty** | The Resident filter page isn't archived in those years; the full directory adds about 19 emeritus faculty with no type label. Keeps scope consistent with 2025 |
| 27 | Law 2023 roster = the **Resident filter** (`?faculty_type=521`), not the Quick Guide | Both are archived in 2023 on different templates; the filter page is closer (42 vs 70 days) and matches the 2024–2025 definition. Profiles may be on either template, so `law_drupal_auto` detects it |
| 28 | Keep the time windows as set (profiles ±180 days); don't widen them or fill gaps from other years | A row's data must come from near its year. The 14 2016 gaps stay `not_archived`; the browser shows 2015 captures for them |
| 29 | Person key = any shared normalized name, computing ID, profile number or ORCID | One person can change name form, URL slug or profile number between years (Sánchez León, Oliar, Ryan); any one shared ID links them. Cases with more than one computing ID or name are flagged in `review_note` |
| 30 | `roster_additions`: add a person missing from an archived roster only when confirmed by hand, and only from a profile capture inside the normal window | Rosters can drop people for site reasons (Szeptycki 2023). The row records the roster page that does list them and says "manual addition" in `method`. Unconfirmed gaps (McShane 2022) stay gaps |
| 31 | Education (degrees) is its own column, not part of `bio` | The Drupal 7 bio container includes the degree list; the other templates keep it separate. Degrees are useful data on their own, and a bio should be only the narrative text (step 8, §5.13) |
| 32 | `scope` from the roster: section headings in 2015–16, the roster's own definition in other years; `resident` is the comparable series | Rosters before 2017 also list visiting and other-discipline faculty; the later rosters are resident only. Tagging, not dropping, keeps both views (§5.14) |
| 33 | The web "2005" data is a **2006** source: `faculty_2006_directory.csv`, year 2006. Website 2005 is empty (Registrar only). The 2006 roster is `resident.htm` (`faculty_2006.csv`) | Nothing was archived in 2005; the directory was captured 20060829 and lists the same 76 resident faculty as the 2006 roster (§5.15). It is kept as a second 2006 source for its office numbers. The scraper still selects it with `--year 2005` (its cache and manifest) |
| 34 | Combined table keeps both ranks in overlap years (`ureg_rank`, `web_rank`) | The Registrar rank is the official category; the website title is more detailed and current |
| 36 | 2009's "Short-Course Faculty" roster section is scope `visiting` (`scope_source` keeps the heading) | Short-course teachers are visitors; other years list them under "Visiting Faculty" (§5.17) |
| 37 | Panel ignores a website ID that one source-year gives to two different names | A roster linking error (2009: Martin and McEvoy both link FHPbI/1187875) would otherwise merge two people (§5.17) |
| 35 | Panel links the same first + last name across records when middle names are compatible (one missing, or same initials) and the two never share a source-year; each such link is noted for review | The Registrar adds and drops middle initials between years (Michael Gilbert 2009–11, Michael D. Gilbert 2012–15), which split 6 people. Requiring no same-year overlap keeps two concurrent people with one name apart (§5.16) |

---

## 7. Data model (draft)

**Person:** person_id, name variants, ORCID, Google Scholar, SSRN, id_source, match_confidence
**Person-Year:** person_id, year, school, department, rank, faculty_type, website_link, bio, research_interests, keywords (stated), dept_address, office_number, source (ureg/web), snapshot timestamp, days from target, extraction method

Every empty cell carries a status or missingness code.

---

## 8. Files

| File | Purpose | Status |
|---|---|---|
| `ureg_catalogs.csv` | catoid → type, year, listing, layout | Complete; **in `~/Downloads`, not in the repo** |
| `school_names.csv` | Name-in-Record → canonical school | Complete for snapshot years; **in `~/Downloads`** |
| `school_year_matrix.csv`, `_heatmap.png` | Coverage matrix and figure | Complete; Medicine 2005–2015 should become "partial"; **in `~/Downloads`** |
| `enumerate_catalogs.py` | Catalog enumeration | Not needed (console method used); not on this computer |
| `ureg_parser.py`, `manifest_layout_a.csv` | Early versions | Superseded (`ureg_parser.py` only in `~/Downloads`) |
| `README.md` | File-by-file guide to the repo | Added 2026-11-28 |
| `ureg_layout_a_parser.py` | ureg parser, all layouts | Done; run on 188 pages |
| `combine_ureg_rosters.py` | Combine rosters + counts | Done |
| `ureg_out/layout_[a,b,c]_*.csv` | Parser outputs | Complete pending by-hand fixes |
| `ureg_out/ureg_roster_2005_2015.csv` | Combined roster | Complete pending by-hand fixes |
| `ureg_out/ureg_counts_by_school_year.csv` | Counts | Complete |
| `wayback_law_scraper.py` | Wayback scraper; per-year `CONFIG` for 2005, 2015–2025 (incl. `roster_additions`); extractors `law_notes_directory_card`, `law_fhp_2015`, `law_drupal7_2019`, `law_drupal_2025`, `law_drupal_auto`; cross-year person key in `write_people` | Law website years done (§5.6, §5.10–5.12) |
| `wayback_law/faculty_<year>.csv` | Person-year rows | 2006_directory (78; formerly "2005", decision #33), 2015 (121), 2016 (110), 2017 (90), 2018 (88), 2019 (87), 2020 (90), 2021 (99), 2022 (103), 2023 (106, incl. 1 manual addition), 2024 (108), 2025 (104) = **1,184**. 2006–2014: fetch running (task 3) |
| `wayback_law/people.csv`, `changelog.csv` | Person table (linked by name, computing ID, profile number or ORCID; `review_note` flags), roster per year | 192 people; 7 flagged, all checked (§5.12). Rebuilt from the years passed to `parse`, so always parse all 12 years |
| `wayback_law/manifest_<year>.json` | Provenance for every fetched page | 2005, 2015–2025 (2023 includes Szeptycki's profile from `roster_additions`) |
| `wayback_law/discover_<year>.csv` | Index-search candidates | 2005, 2015, 2018–2020, 2022–2025 (2016, 2017 and 2021 searches failed; homepage links used instead) |
| `wayback_law/homepage_links_<year>.csv` | Faculty links on the archived homepage | 2005, 2015–2025 |
| `wayback_law/homepage_captures_<year>.csv` | Homepage captures, written when the homepage was a redirect | 2005, 2015, 2016, 2017 |
| `wayback_law/cache/` | Raw archived pages | 1,203 pages, 113 MB (gitignored) |
| `match_web_ureg.py` | Website ↔ ureg matcher (§5.9) | Done; 4 review pairs provisionally accepted |
| `llm_compare.py`, `wayback_law/llm_compare/` | Python vs. LLM comparison (§5.13); `round1_original_python/`, `round2_fixed_python/` hold the two scorings: `sample` / `run` or `export` + `import` / `score`; `sample.csv`, `llm_inputs.zip` (upload bundle, gitignored), `out/*.json` (paid answers, keep), `compare.csv`, `adjudicate.csv` (hand decisions, keep), `summary.csv` | Done for Law (chat run, 2026-12-08) |
| `wayback_law/match/match_*.csv`, `match_summary.csv`, `match_decisions.csv` | matcher outputs; decisions file is hand-edited | Law 2006 directory and 2006–2015 |
| `build_law_panel.py`, `wayback_law/panel/` | Combined person-year table (§5.16): `law_person_year.csv`, `law_people.csv` (IDs, years, review notes), `panel_counts.csv` | Built on all Law years 2005–2025 (2026-12-11) |
| `.gitignore` | Ignores HTML, caches, `__pycache__`, `.DS_Store` | Added 2026-11-19 |

---

## 9. Open items

**Inclusion decisions (before counts are final):**
- [ ] Core definition (suggested: active, non-honorary; exclude retired/emeritus, honorary in every year)
- [ ] Adjunct/part-time: separate category? (Law drops them after 2006)
- [ ] General Faculty (Darden, no rank)
- [ ] Dean's-office-only people: exclude from faculty, keep in listings
- [ ] SCPS: exclude or separate
- [ ] Medicine basic sciences under GSAS: assign to Medicine or A&S
- [ ] Update coverage matrix: Medicine 2005–2015 = partial

**Data checks:**
- [ ] By-hand name fixes (§3.2)
- [ ] Department-name mapping (renames, punctuation)
- [ ] A&S 2007 undercount: document only (suggested), or estimate

**Phase 2:** see §5.8.

**Other:**
- [ ] Email the Registrar: faculty-listing cutoff after 2015–16, pre-2005 Records, bulk access
- [ ] Decide whether 2000–2004 are in scope
- [ ] Add regression tests for the ureg parser (§3.2)

---

## 10. Adapting this to another university

Find these out first:
1. Catalog platform (Acalog/Modern Campus, CourseLeaf, other) and whether past editions are online
2. Earliest online edition
3. Which editions list faculty, and when listings stop
4. Layout changes across years
5. Schools founded, merged, renamed
6. Schools never listed (like UVA Medicine)
7. Website sources for every school-year not covered, and whether the old site used a CMS like Lotus Notes (§5.5)

Then build the coverage matrix before extracting anything.

**Console commands (Acalog sites).** List catalogs and IDs on the catalog archive page:
```js
copy([...new Map([...document.querySelectorAll('a[href*="catoid="]')]
  .map(a => [a.href.match(/catoid=(\d+)/)[1], a.textContent.trim()]))]
  .map(([id, name]) => `${id}\t${name}`).join('\n'))
```
List schools and navoids on any catalog page:
```js
(() => {
  const rows = [...new Map([...document.querySelectorAll('a[href*="navoid="]')]
    .filter(a => /School|College|Darden|Curry|McIntire|Batten/i.test(a.textContent))
    .map(a => [a.href.match(/navoid=(\d+)/)[1], a.textContent.trim().replace(/\s+/g, ' ')]))];
  console.log(rows.length ? rows.map(r => r.join('\t')).join('\n') : 'No school links found on this page');
})();
```

---

## 11. Time log

| Phase / step | Time spent | Notes |
|---|---|---|
| Phase 0: catalog enumeration | | |
| Phase 0: faculty listing checks | | |
| Phase 0: school lists | | |
| Phase 1: layout A page saving (80 pages) | | |
| Phase 1: layout A parser development and review | | |
| Phase 1: layouts B and C page saving (106 pages) | | |
| Phase 1: layouts B and C review | | |
| Phase 2: Law Wayback discovery | | |
