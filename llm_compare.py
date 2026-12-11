"""
Step 8: Python extractors vs. an LLM on the same archived profile pages (Law pilot).

  1. sample  -> wayback_law/llm_compare/sample.csv   (~30 profiles across all page templates; no network)
  2. run     -> wayback_law/llm_compare/out/<id>.json (one Claude call per profile; COSTS MONEY;
                                                        already-saved answers are reused, never re-billed)
     or, to do step 2 in a Claude chat (e.g. the desktop app) instead of the API:
     export  -> wayback_law/llm_compare/llm_inputs.zip  (instructions, 30 cleaned pages, raw pages, scripts)
     import  <answers file>  -> out/<id>.json            (same format as `run`, so `score` needs no change)
  3. score   -> wayback_law/llm_compare/compare.csv   (field by field: agree / disagree)
                wayback_law/llm_compare/adjudicate.csv (disagreements only: fill in `correct` by hand)
                wayback_law/llm_compare/summary.csv    (accuracy per field and template, after adjudication)

Gold standard: where Python and the LLM agree, both are counted correct (spot-check some of these);
where they disagree, you decide by hand in adjudicate.csv: python / llm / both / neither.

Rounds (--round, before the subcommand; each has its own folder, sample and answers):
  main         (default) 2005-06 directory and 2015-2025: Lotus Notes card, 2015-16 sidebar, Drupal 7, current
               -> wayback_law/llm_compare/
  fhp_2006_14  2006-2014 Lotus Notes faculty home pages: table layout (2006; 2007-11) and sidebar layout
               (2011-14); also scores education -> wayback_law/llm_compare/fhp_2006_14/

Usage:
  python llm_compare.py --round fhp_2006_14 sample      # same subcommands for any round
  python llm_compare.py sample
  python llm_compare.py run --dry-run       # size and cost estimate, no API calls
  python llm_compare.py run                 # needs `pip install anthropic` and credentials
  python llm_compare.py export            # then upload llm_inputs.zip to the chat
  python llm_compare.py import answers.jsonl --model "<model shown in the chat>"
  python llm_compare.py score
"""
import argparse
import csv
import difflib
import json
import random
import re
import sys
import zipfile
from pathlib import Path

import wayback_law_scraper as w

OUT = Path("wayback_law/llm_compare")
YEARS = [2005, 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025]   # scraper CONFIG keys


def faculty_file(y):
    """The scraper's output file for CONFIG year y (2005 is written as faculty_2006_directory.csv)."""
    return w.OUT / w.CONFIG[y].get("output_file", f"faculty_{y}.csv")
MODEL = "claude-opus-5-5"
PRICE_IN, PRICE_OUT = 4.00, 20.00          # $ per million tokens for MODEL
SEED = 8                                   # fixed so the sample is reproducible

# How many profiles to draw from each page template (30 in total, plus forced edge cases).
QUOTA = {"notes_card_2005": 4, "fhp_2015_16": 7, "drupal7": 10, "current": 9}
# Edge cases always included: (year, name). No bio on the page; /wang link; 2023 Drupal 7 capture.
FORCED = [(2025, "Josh Bowers"), (2025, "Xiao Wang")]

FIELDS = ["name", "rank", "bio", "research_interests", "keywords", "dept_address",
          "office_number", "orcid", "google_scholar", "ssrn"]
LIST_FIELDS = {"rank", "research_interests", "keywords", "education"}   # Python joins these with " | "
ROUND = "main"
MISSING = {w.NOT_PRESENT, w.NOT_ARCHIVED, w.NA, ""}

SYSTEM = """You extract data from one archived faculty profile page from a university law school website.
The user message is the page's HTML with scripts, styles and navigation removed.

Fill every field of the JSON schema from what the page shows:
- name: the person's name as written.
- rank: every title or position listed for the person, one per list item, exactly as written
  (e.g. ["Professor of Law", "Director, Program in Law and Public Service"]).
- bio: the biography, copied verbatim. Do not summarize, shorten, reword or fix it. Keep paragraph
  breaks as blank lines. Do not include the name heading, titles, contact details or lists of publications.
- research_interests: research interests only if the page lists them under that kind of heading.
- keywords: areas of expertise, subjects or tags only if the page shows them as a list or tags.
  Never derive them from the bio.
- dept_address: the school's or department's postal address if shown.
- office_number: the person's own office or room (not an assistant's).
- orcid, google_scholar, ssrn: the full URL or ID only if a link or ID appears on the page.

Use null for anything the page doesn't show. Never infer, guess, or use outside knowledge."""
EDUCATION_RULE = """- education: the person's degrees, one per list item, exactly as written
  (e.g. ["J.D., Harvard Law School, 1991", "B.A., Yale University, 1987"]). Not degrees mentioned in the bio.
"""

def make_schema(fields):
    return {"type": "object",
            "properties": {f: (_list_or_null if f in LIST_FIELDS else _str_or_null) for f in fields},
            "required": fields, "additionalProperties": False}


_s = {"type": "string"}
_n = {"type": "null"}
_str_or_null = {"anyOf": [_s, _n]}
_list_or_null = {"anyOf": [{"type": "array", "items": _s}, _n]}
SCHEMA = make_schema(FIELDS)


def template_fhp(year, cache_file):
    """2006-2014 Lotus Notes faculty pages (see law_fhp_auto in the scraper)."""
    if w.soup_of(cache_file).select_one("div.faculty_body"):
        return "fhp_sidebar_2011_14"
    return "fhp_table_2006" if year == 2006 else "fhp_table_2007_11"


ROUNDS = {
    "fhp_2006_14": {
        "OUT": Path("wayback_law/llm_compare/fhp_2006_14"),
        "YEARS": list(range(2006, 2015)),
        "QUOTA": {"fhp_table_2006": 6, "fhp_table_2007_11": 14, "fhp_sidebar_2011_14": 10},
        # PrFHPbW view (2006); 2011 sidebar_left variant; Verdier (body div closes before the bio)
        "FORCED": [(2006, "Margo A. Bagley"), (2011, "Kerry Abrams"), (2011, "Pierre-Hugues Verdier")],
        "FIELDS": FIELDS + ["education"],
        "template_of": template_fhp,
    },
}


def use_round(name):
    """Switch the module settings to another comparison round (see the docstring)."""
    global ROUND, OUT, YEARS, QUOTA, FORCED, FIELDS, SCHEMA, SYSTEM, template_of
    if name == "main":
        return
    r = ROUNDS[name]
    ROUND, OUT, YEARS, QUOTA, FORCED, FIELDS = name, r["OUT"], r["YEARS"], r["QUOTA"], r["FORCED"], r["FIELDS"]
    template_of = r["template_of"]
    SCHEMA = make_schema(FIELDS)
    if "education" in FIELDS:
        SYSTEM = SYSTEM.replace("- dept_address:", EDUCATION_RULE + "- dept_address:")


# ----------------------------------------------------------------------------
# sample
# ----------------------------------------------------------------------------
def template_of(year, cache_file):
    if year == 2005:
        return "notes_card_2005"
    if year in (2015, 2016):
        return "fhp_2015_16"
    soup = w.soup_of(cache_file)
    return "current" if soup.select_one("h1.page-title") else "drupal7"


def profile_rows():
    """Every parsed person-year row that has an archived profile page, with its cache file."""
    def key(u):
        u = re.sub(r"^https?://", "", u.lower())
        return re.sub(r"^([^/]+):(80|443)(?=/|$)", r"\1", u)

    out = []
    for y in YEARS:
        cache = {key(p["url"]): p for p in w.load_manifest(y) if p["role"] == "profile" and p["status"] == "ok"}
        for r in csv.DictReader(open(faculty_file(y), encoding="utf-8")):
            p = cache.get(key(r["website_link"]))
            if p:
                out.append({**r, "year": str(y), "cache_file": p["cache_file"], "template": template_of(y, p["cache_file"])})
    return out


def sample():
    rows = profile_rows()
    rng = random.Random(SEED)
    picked, people = [], set()

    def take(r):
        picked.append(r)
        people.add(w.profile_ids(r["website_link"])[1] or r["name"].lower())

    for y, n in FORCED:
        take(next(r for r in rows if int(r["year"]) == y and r["name"] == n))
    if ROUND == "main":
        # one 2023 profile captured on the old template (the switch year)
        d7_2023 = [r for r in rows if r["year"] == "2023" and r["template"] == "drupal7"]
        take(rng.choice(d7_2023))

    for tmpl, n in QUOTA.items():
        pool = [r for r in rows if r["template"] == tmpl]
        rng.shuffle(pool)
        have = sum(r["template"] == tmpl for r in picked)
        years_used = {}
        per_year = max(2, -(-n // len({r["year"] for r in pool})))   # spread across the template's years
        for r in pool:
            if have >= n:
                break
            pid = w.profile_ids(r["website_link"])[1] or r["name"].lower()
            if pid in people or years_used.get(r["year"], 0) >= per_year:   # distinct people
                continue
            years_used[r["year"]] = years_used.get(r["year"], 0) + 1
            take(r)
            have += 1

    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "sample.csv", "w", newline="", encoding="utf-8") as f:
        cols = ["id", "year", "template", "name", "website_link", "cache_file"]
        wr = csv.DictWriter(f, fieldnames=cols)
        wr.writeheader()
        for i, r in enumerate(sorted(picked, key=lambda r: (r["template"], r["year"], r["name"])), 1):
            wr.writerow({"id": f"s{i:02d}", **{c: r[c] for c in cols[1:]}})
    by = {}
    for r in picked:
        by[r["template"]] = by.get(r["template"], 0) + 1
    print(f"{len(picked)} profiles -> {OUT / 'sample.csv'}  by template: {by}")


# ----------------------------------------------------------------------------
# run
# ----------------------------------------------------------------------------
def load_sample():
    path = OUT / "sample.csv"
    if not path.exists():
        sys.exit("Run `python llm_compare.py sample` first.")
    return list(csv.DictReader(open(path, encoding="utf-8")))


def page_text(s):
    return (f"Source: {s['website_link']} (archived snapshot, year {s['year']})\n\n"
            + w.clean_page(s["cache_file"], keep_footer=True))


def run(dry_run=False, effort="low"):
    samples = load_sample()
    (OUT / "out").mkdir(parents=True, exist_ok=True)
    todo = [s for s in samples if not (OUT / "out" / f"{s['id']}.json").exists()]
    chars = sum(len(page_text(s)) for s in todo)
    est_in = chars / 3.5 + len(todo) * 600          # rough: ~3.5 characters per token for HTML, plus prompt
    est_out = len(todo) * 1500                       # verbatim bios are the bulk of the output
    est = est_in / 1e6 * PRICE_IN + est_out / 1e6 * PRICE_OUT
    print(f"{len(samples)} sampled, {len(todo)} still to run; about {est_in:,.0f} input and "
          f"{est_out:,.0f} output tokens = about ${est:.2f} with {MODEL}")
    if dry_run or not todo:
        return

    import anthropic                       # imported here so `sample`, `score` and --dry-run work without it
    client = anthropic.Anthropic()
    spent = 0.0
    for s in todo:
        try:
            resp = client.beta.messages.create(
                model=MODEL,
                max_tokens=16000,
                system=SYSTEM,
                messages=[{"role": "user", "content": page_text(s)}],
                output_config={"effort": effort,
                               "format": {"type": "json_schema", "schema": SCHEMA}},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",      # if this model declines, the API retries on a fallback model
            )
        except anthropic.APIStatusError as e:
            print(f"  {s['id']} API error {e.status_code}: {e.message}")
            continue
        except anthropic.APIConnectionError:
            print(f"  {s['id']} network error; stopping (rerun to continue)")
            break
        if resp.stop_reason in ("refusal", "max_tokens"):
            print(f"  {s['id']} stopped: {resp.stop_reason}; not saved")
            continue
        text = next(b.text for b in resp.content if b.type == "text")
        u = resp.usage
        cost = u.input_tokens / 1e6 * PRICE_IN + u.output_tokens / 1e6 * PRICE_OUT
        spent += cost
        record = {"id": s["id"], "model": resp.model, "effort": effort, "extracted": json.loads(text),
                  "usage": {"input_tokens": u.input_tokens, "output_tokens": u.output_tokens},
                  "cost_usd": round(cost, 4)}
        (OUT / "out" / f"{s['id']}.json").write_text(json.dumps(record, indent=2, ensure_ascii=False),
                                                     encoding="utf-8")
        print(f"  {s['id']} {s['year']} {s['name']}: {u.input_tokens:,} in / {u.output_tokens:,} out  ${cost:.3f}")
    print(f"done; this run cost about ${spent:.2f}")


# ----------------------------------------------------------------------------
# export / import: do the LLM step in a Claude chat instead of the API
# ----------------------------------------------------------------------------
CHAT_INSTRUCTIONS = """# Python vs. LLM comparison: instructions for the chat

You are the LLM side of a comparison between hand-written Python extractors and an LLM, on 30
archived faculty profile pages from the University of Virginia School of Law (Wayback Machine).

## What to do
For each file in `pages/` (s01.txt ... s30.txt), read the page and extract the fields below,
following the extraction rules exactly. Each page file is the exact input the API version would
have sent: a source line, then the page's HTML after `clean_page(cache_file, keep_footer=True)`.

**Read each page and extract the fields yourself.** Do not write or run code (BeautifulSoup,
regular expressions, etc.) to pull fields out of the HTML: the point is to measure what an LLM
extracts by reading, against what the Python extractors in `wayback_law_scraper.py` extract.
Don't look at the Python extractors or any CSV output before answering, so your answers aren't
anchored on them. You may use code only to list, open and check files and to validate your JSON.

`raw/` holds the 30 original archived pages and `scripts/` the two scripts, only so you can check
that `pages/` matches `clean_page()`. You don't need them to do the task.

## Extraction rules (the same system prompt the API run uses)
{system}

## Output format
One line per page, in a file named `answers.jsonl` (JSON Lines), 30 lines in all:

    {{"id": "s01", "extracted": {{ ...the {nfields} fields... }}}}

`extracted` must match this JSON schema exactly: all {nfields} keys present, `null` when the page doesn't
show the field, lists for {lists}:

```json
{schema}
```

Bios are long; it's fine to work in batches (e.g. 5 pages at a time) and add lines to the file as you go.
Keep each bio verbatim: no "...", no summarizing, no fixing typos.

## Sample
`sample.csv` lists the 30 pages: id, year, page template, name, profile URL.
"""


def export():
    samples = load_sample()
    zpath = OUT / "llm_inputs.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("INSTRUCTIONS.md", CHAT_INSTRUCTIONS.format(system=SYSTEM, schema=json.dumps(SCHEMA, indent=2), nfields=len(FIELDS),
                                                             lists=" / ".join(f for f in FIELDS if f in LIST_FIELDS)))
        z.writestr("schema.json", json.dumps(SCHEMA, indent=2))
        z.write(OUT / "sample.csv", "sample.csv")
        for s in samples:
            z.writestr(f"pages/{s['id']}.txt", page_text(s))
            z.write(s["cache_file"], f"raw/{s['id']}_{Path(s['cache_file']).name}")
        z.write("llm_compare.py", "scripts/llm_compare.py")
        z.write("wayback_law_scraper.py", "scripts/wayback_law_scraper.py")
    print(f"{len(samples)} pages -> {zpath} ({zpath.stat().st_size / 1e6:.1f} MB). Upload it to the chat and "
          f"ask it to follow INSTRUCTIONS.md.")


def check_extracted(x):
    """Problems with one answer against SCHEMA (empty list = valid)."""
    if not isinstance(x, dict):
        return ["not an object"]
    errs = [f"missing {k}" for k in FIELDS if k not in x] + [f"extra key {k}" for k in x if k not in FIELDS]
    for k in FIELDS:
        v = x.get(k)
        if v is None:
            continue
        if k in LIST_FIELDS and not (isinstance(v, list) and all(isinstance(i, str) for i in v)):
            errs.append(f"{k} should be a list of strings or null")
        if k not in LIST_FIELDS and not isinstance(v, str):
            errs.append(f"{k} should be a string or null")
    return errs


def import_answers(path, model, overwrite=False):
    """Read the chat's answers (JSON Lines, or one JSON list/object) into out/<id>.json."""
    text = Path(path).read_text(encoding="utf-8").strip()
    try:
        data = json.loads(text)
        items = data if isinstance(data, list) else \
            [{"id": k, "extracted": v} for k, v in data.items()] if "id" not in data else [data]
    except json.JSONDecodeError:
        items = [json.loads(line) for line in text.splitlines() if line.strip()]
    ids = {s["id"] for s in load_sample()}
    (OUT / "out").mkdir(parents=True, exist_ok=True)
    saved, bad = 0, 0
    for it in items:
        i, x = it.get("id"), it.get("extracted")
        errs = (["unknown id"] if i not in ids else []) + check_extracted(x)
        if errs:
            print(f"  {i}: NOT saved: {'; '.join(errs)}")
            bad += 1
            continue
        dest = OUT / "out" / f"{i}.json"
        if dest.exists() and not overwrite:
            print(f"  {i}: already saved; kept the existing answer (use --overwrite to replace)")
            continue
        dest.write_text(json.dumps({"id": i, "model": model, "effort": "chat", "source": "chat (manual)",
                                    "extracted": x, "usage": None, "cost_usd": None},
                                   indent=2, ensure_ascii=False), encoding="utf-8")
        saved += 1
    missing = sorted(ids - {p.stem for p in (OUT / "out").glob("*.json")})
    print(f"{saved} saved, {bad} rejected -> {OUT / 'out'}" + (f"; still missing: {', '.join(missing)}" if missing else "; all 30 present"))


# ----------------------------------------------------------------------------
# score
# ----------------------------------------------------------------------------
def norm_text(x):
    x = (x or "").replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    x = re.sub(r"\s+", " ", x).strip()
    return re.sub(r"\s+([,.;:!?)])", r"\1", x)      # Python bios have stray spaces before punctuation


def norm_id(x):
    """ORCID / Scholar / SSRN: compare the identifier, not the URL form."""
    x = (x or "").strip().lower()
    m = re.search(r"\d{4}-\d{4}-\d{4}-\d{3}[\dx]", x) or re.search(r"user=([\w-]+)", x) \
        or re.search(r"(?:per_id|author_id|id)=(\d+)", x)
    return m.group(1) if m and m.groups() else (m.group(0) if m else x.rstrip("/"))


def compare(field, py, llm):
    """-> (python_value, llm_value, verdict, similarity)"""
    py = "" if py in MISSING else py
    if field in LIST_FIELDS:
        llm_list = llm or []
        a = {norm_text(v).lower() for v in py.split(" | ") if v.strip()} if py else set()
        b = {norm_text(v).lower() for v in llm_list if v and v.strip()}
        llm_s = " | ".join(llm_list)
        if not a and not b:
            return py, llm_s, "agree (both empty)", 1.0
        sim = len(a & b) / len(a | b)
        return py, llm_s, "agree" if sim == 1 else ("python only" if not b else "llm only" if not a else "disagree"), sim
    llm = llm or ""
    if field in ("orcid", "google_scholar", "ssrn"):
        a, b = norm_id(py), norm_id(llm)
    else:
        a, b = norm_text(py), norm_text(llm)
        if field != "bio":
            a, b = a.lower(), b.lower()
    if not a and not b:
        return py, llm, "agree (both empty)", 1.0
    if not b:
        return py, llm, "python only", 0.0
    if not a:
        return py, llm, "llm only", 0.0
    sim = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
    ok = sim >= 0.98 if field == "bio" else a == b      # bios: allow tiny whitespace/encoding differences
    return py, llm, "agree" if ok else "disagree", round(sim, 3)


def score():
    samples = load_sample()
    adj_path = OUT / "adjudicate.csv"
    decided = {}
    if adj_path.exists():                     # keep decisions already made by hand
        for r in csv.DictReader(open(adj_path, encoding="utf-8")):
            if r["correct"].strip():
                decided[(r["id"], r["field"])] = (r["correct"].strip().lower(), r["note"])
    py_rows = {}
    for y in YEARS:
        for r in csv.DictReader(open(faculty_file(y), encoding="utf-8")):
            py_rows[(str(y), r["website_link"])] = r

    comp, adj, missing = [], [], 0
    for s in samples:
        path = OUT / "out" / f"{s['id']}.json"
        if not path.exists():
            missing += 1
            continue
        llm = json.loads(path.read_text(encoding="utf-8"))["extracted"]
        py = py_rows[(s["year"], s["website_link"])]
        for f in FIELDS:
            pv, lv, verdict, sim = compare(f, py[f], llm.get(f))
            row = {"id": s["id"], "year": s["year"], "template": s["template"], "name": s["name"],
                   "field": f, "verdict": verdict, "similarity": sim, "python": pv, "llm": lv}
            comp.append(row)
            if not verdict.startswith("agree"):
                c, note = decided.get((s["id"], f), ("", ""))
                adj.append({**row, "python": pv[:2000], "llm": lv[:2000], "correct": c, "note": note})
    if not comp:
        sys.exit("No LLM answers yet. Run `python llm_compare.py run` first.")

    with open(OUT / "compare.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(comp[0].keys()))
        wr.writeheader()
        wr.writerows(comp)
    cols = ["id", "year", "template", "name", "field", "verdict", "similarity", "correct", "note", "python", "llm"]
    with open(adj_path, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=cols)
        wr.writeheader()
        wr.writerows({c: r[c] for c in cols} for r in adj)

    # accuracy: agreements count for both; disagreements count as adjudicated (blank = undecided)
    summ = []
    for group in ["all"] + sorted({r["template"] for r in comp}):
        for f in FIELDS:
            rows = [r for r in comp if r["field"] == f and group in ("all", r["template"])]
            n = len(rows)
            agree = sum(r["verdict"].startswith("agree") for r in rows)
            dis = [r for r in rows if not r["verdict"].startswith("agree")]
            dec = [decided.get((r["id"], f), ("", ""))[0] for r in dis]
            py_ok = agree + sum(d in ("python", "both") for d in dec)
            llm_ok = agree + sum(d in ("llm", "both") for d in dec)
            und = sum(d == "" for d in dec)
            summ.append({"group": group, "field": f, "profiles": n, "agree": agree, "disagree": len(dis),
                         "undecided": und,
                         "python_correct": f"{py_ok}/{n - und}" if n - und else "",
                         "llm_correct": f"{llm_ok}/{n - und}" if n - und else ""})
    with open(OUT / "summary.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(summ[0].keys()))
        wr.writeheader()
        wr.writerows(summ)

    print(f"{len(samples) - missing} profiles scored ({missing} without an LLM answer yet)")
    print(f"{'field':20s} {'agree':>6s} {'disagree':>9s} {'undecided':>10s} {'python ok':>10s} {'llm ok':>8s}")
    for r in summ:
        if r["group"] == "all":
            print(f"{r['field']:20s} {r['agree']:6d} {r['disagree']:9d} {r['undecided']:10d} "
                  f"{r['python_correct']:>10s} {r['llm_correct']:>8s}")
    print(f"-> {OUT / 'compare.csv'}, {adj_path} (fill in `correct`: python / llm / both / neither), "
          f"{OUT / 'summary.csv'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--round", default="main", choices=["main", *ROUNDS],
                    help="which comparison (default main); each round has its own folder")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sample")
    r = sub.add_parser("run")
    r.add_argument("--dry-run", action="store_true", help="estimate size and cost; no API calls")
    r.add_argument("--effort", default="low", choices=["low", "medium", "high"],
                   help="extraction is simple; low is usually enough (default)")
    sub.add_parser("export", help="bundle the 30 cleaned pages + instructions for a Claude chat")
    i = sub.add_parser("import", help="read the chat's answers into out/<id>.json")
    i.add_argument("answers", help="answers.jsonl from the chat (or a JSON list / {id: fields} object)")
    i.add_argument("--model", required=True, help='model named in the chat, e.g. "Claude Opus 5.5 (desktop chat)"')
    i.add_argument("--overwrite", action="store_true", help="replace answers already saved")
    sub.add_parser("score")
    a = ap.parse_args()
    use_round(a.round)
    if a.cmd == "sample":
        sample()
    elif a.cmd == "run":
        run(a.dry_run, a.effort)
    elif a.cmd == "export":
        export()
    elif a.cmd == "import":
        import_answers(a.answers, a.model, a.overwrite)
    else:
        score()


if __name__ == "__main__":
    main()
