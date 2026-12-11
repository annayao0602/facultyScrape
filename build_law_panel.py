#!/usr/bin/env python3
"""
build_law_panel.py: the combined Law person-year table (task 4).

One row per person per academic year, 2005-2025, from two sources:
  Registrar ("ureg")  ureg_out/ureg_roster_2005_2015.csv, school = Law       (2005-2015)
  Website (Wayback)   wayback_law/faculty_<year>.csv, the roster for that year (2006-2025 when task 3 is done)
                      wayback_law/faculty_2006_directory.csv, a second 2006 source (offices; decision #33)

Linking people (union of records that share any of these):
  - the same normalized full name (accents, punctuation, titles and Jr./III ignored)
  - website identifiers: computing ID (Drupal URLs, 2006 PrFHPbW links), profile number, ORCID
  - the matcher's website <-> Registrar pairs for a year (wayback_law/match/match_*.csv, status "both":
    exact, relaxed and hand-decided matches)
  - the same first + last name with compatible middle names ("Michael Gilbert" / "Michael D. Gilbert";
    not "Margaret V. Riley" / "Margaret F. Riley"), only when the two never appear in the same year in
    the same source. The Registrar drops or adds middle initials between years. Every such link is
    noted in law_people.csv `review_note` so it can be checked.
Remaining same first + last names under different person_ids are flagged in `review_note`.

Inclusion: everyone listed by either source is kept, with flags (ureg_faculty_type, ureg_core_suggested,
scope); who counts as "core" faculty is a later decision (PROGRESS.md §9), made by filtering, not rebuilding.

Outputs (wayback_law/panel/)
  law_person_year.csv   one row per person-year
  law_people.csv        one row per person: IDs, name variants, years in each source, review notes
  panel_counts.csv      per year: people, both / web only / Registrar only, by scope

Usage
  python build_law_panel.py            # rerun after any parse or matcher run; reads files only
"""
import csv
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

UREG = Path("ureg_out/ureg_roster_2005_2015.csv")
WEB = Path("wayback_law")
MATCH = WEB / "match"
OUT = WEB / "panel"
SCHOOL = "Law"
YEARS = range(2005, 2026)
UREG_YEARS = range(2005, 2016)
MISSING = {"not_present", "not_archived", "not_applicable", ""}

WEB_FIELDS = ["rank", "scope", "scope_source", "bio", "research_interests", "keywords", "education",
              "dept_address", "office_number", "orcid", "google_scholar", "ssrn", "website_link",
              "roster_snapshot_ts", "profile_snapshot_ts", "profile_days_from_target"]


# ----------------------------------------------------------------------------
# names and identifiers
# ----------------------------------------------------------------------------
def fold(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()


def name_key(n):
    """'John C. Jeffries, Jr.' and 'John C. Jeffries Jr.' -> 'john c jeffries'; 'Sánchez' -> 'sanchez'."""
    n = fold(n).lower()
    n = re.sub(r"\b(prof(essor)?|dr|mr|ms|mrs|j\.?d|ph\.?d|ll\.?m|esq|lord)\b\.?", " ", n)
    n = re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", " ", n)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z ]", " ", n)).strip()


def first_last(n):
    p = name_key(n).split()
    return (p[0], p[-1]) if len(p) >= 2 else None


CID_RE = re.compile(r"^[a-z]{2,3}([0-9][a-z]{0,3})?$")   # UVA computing ID: do2n, mem2a, or old-style initials (ewk); early Drupal slugs were sometimes nicknames (doliar, jryan)


def web_ids(link):
    """Identifier keys from a website profile link (namespaced, so the numbering eras can't collide)."""
    link = link or ""
    keys = []
    m = re.search(r"/faculty/profile/([^/?#]+)/([^/?#]+)", link)          # Drupal 2017+: <cid>/<number>
    if m:
        slug = m.group(1).lower()
        keys.append(("cid:" if CID_RE.match(slug) else "slug:") + slug)
        if m.group(2).isdigit():
            keys.append("num:" + m.group(2))
    m = re.search(r"/FHPbI/([0-9A-Fa-f]+)$", link)                       # Lotus Notes home page
    if m:
        i = m.group(1)
        # 7-digit decimal IDs (2010s) are the same numbers the Drupal site kept; 4-character hex IDs are older
        keys.append(("num:" if len(i) >= 6 and i.isdigit() else "fhp:") + i.lower())
    m = re.search(r"/PrFHPbW/([A-Za-z0-9]+)$", link)                     # 2006-09 view keyed by computing ID
    if m:                                                                 # or a nickname (tmcevoy, sprakash)
        slug = m.group(1).lower()
        keys.append(("cid:" if CID_RE.match(slug) else "slug:") + slug)
    if re.search(r"law\.virginia\.edu/wang$", link):
        keys.append("cid:xw3b")                                          # Xiao Wang's custom page (2024-25)
    return keys


# ----------------------------------------------------------------------------
# load
# ----------------------------------------------------------------------------
def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_records():
    """Every listing as a record: ('ureg', year, row) or ('web', year, row) or ('dir', 2006, row)."""
    recs = []
    for r in read(UREG):
        if r["school"] == SCHOOL:
            recs.append({"src": "ureg", "year": int(r["year"]), "name": r["name"], "row": r})
    for path in sorted(WEB.glob("faculty_*.csv")):
        stem = path.stem.replace("faculty_", "")
        if stem.isdigit():
            src, year = "web", int(stem)
        elif stem == "2006_directory":
            src, year = "dir", 2006
        else:
            continue
        for r in read(path):
            recs.append({"src": src, "year": year, "name": r["name"], "row": r, "file": path.name})
    return recs


def load_match_pairs():
    """(web source, web name, ureg year, ureg name) for every matched pair in the matcher's outputs."""
    pairs = []
    for path in sorted(MATCH.glob("match_*.csv")):
        if path.name in ("match_summary.csv", "match_decisions.csv"):
            continue
        for r in read(path):
            if r["status"] == "both":
                pairs.append((r["web_year"], r["web_name"], int(r["ureg_year"]), r["ureg_name"],
                              r["match_method"]))
    return pairs


# ----------------------------------------------------------------------------
# link
# ----------------------------------------------------------------------------
class UnionFind:
    def __init__(self):
        self.p = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def link(recs, pairs):
    uf = UnionFind()
    by_src_name = {}
    # a website ID that one source-year gives to two different names is a roster error (2009 links both
    # David A. Martin and Timothy J. McEvoy to FHPbI/1187875): don't link on it in that source-year
    ids_named = defaultdict(set)
    for r in recs:
        if r["src"] in ("web", "dir"):
            for k in web_ids(r["row"].get("website_link")):
                ids_named[(r["src"], r["year"], k)].add(name_key(r["name"]))
    ambiguous = {k for k, names in ids_named.items() if len(names) > 1}
    for i, r in enumerate(recs):
        node = ("rec", i)
        uf.find(node)
        keys = ["name:" + name_key(r["name"])]
        if r["src"] in ("web", "dir"):
            keys += [k for k in web_ids(r["row"].get("website_link")) if (r["src"], r["year"], k) not in ambiguous]
            o = r["row"].get("orcid", "")
            if o not in MISSING:
                keys.append("orcid:" + o)
        r["keys"] = keys
        for k in keys:
            uf.union(node, ("key", k))
        src_label = "2006_directory" if r["src"] == "dir" else str(r["year"])
        by_src_name[(r["src"] if r["src"] == "ureg" else "web", src_label if r["src"] != "ureg" else str(r["year"]),
                     r["name"])] = i
    link_method = {}
    for web_src, web_name, ureg_year, ureg_name, method in pairs:
        wi = by_src_name.get(("web", web_src, web_name))
        ui = by_src_name.get(("ureg", str(ureg_year), ureg_name))
        if wi is None or ui is None:
            print(f"  WARNING: matcher pair not found in the inputs: {web_src} {web_name!r} / {ureg_year} {ureg_name!r}")
            continue
        uf.union(("rec", wi), ("rec", ui))
        link_method[ui] = link_method[wi] = method
    name_links = link_compatible_names(recs, uf)
    groups = defaultdict(list)
    for i in range(len(recs)):
        groups[uf.find(("rec", i))].append(i)
    return list(groups.values()), link_method, name_links


def middles(n):
    return name_key(n).split()[1:-1]


def compatible(ma, mb):
    """Middle names agree where both are given: [] ~ ['k']; ['d'] ~ ['david']; ['v','w'] !~ ['foster']."""
    return all(a[0] == b[0] for a, b in zip(ma, mb))


def link_compatible_names(recs, uf):
    """Union components that share first + last name, have compatible middles, and never co-occur in a
    source-year. Returns the record indices whose component was joined this way (for review notes)."""
    comps = defaultdict(list)
    for i in range(len(recs)):
        comps[uf.find(("rec", i))].append(i)
    by_fl = defaultdict(list)
    for root, idx in comps.items():
        for fl in {first_last(recs[i]["name"]) for i in idx} - {None}:
            by_fl[fl].append(root)
    joined = set()
    for fl, roots in by_fl.items():
        roots = list(dict.fromkeys(roots))
        for a in range(len(roots)):
            for b in range(a + 1, len(roots)):
                ra, rb = uf.find(("rec", comps[roots[a]][0])), uf.find(("rec", comps[roots[b]][0]))
                if ra == rb:
                    continue
                ia = [i for i in range(len(recs)) if uf.find(("rec", i)) == ra]
                ib = [i for i in range(len(recs)) if uf.find(("rec", i)) == rb]
                ma = {tuple(middles(recs[i]["name"])) for i in ia if first_last(recs[i]["name"]) == fl}
                mb = {tuple(middles(recs[i]["name"])) for i in ib if first_last(recs[i]["name"]) == fl}
                if not all(compatible(x, y) for x in ma for y in mb):
                    continue
                if {(recs[i]["src"], recs[i]["year"]) for i in ia} & {(recs[i]["src"], recs[i]["year"]) for i in ib}:
                    continue
                uf.union(("rec", ia[0]), ("rec", ib[0]))
                joined.update(ia + ib)
    return joined


def person_id(recs, idx):
    """Readable and stable: the computing ID if any, else the earliest profile number, else the name."""
    keys = [k for i in idx for k in recs[i]["keys"]]
    cids = sorted({k[4:] for k in keys if k.startswith("cid:")})
    if cids:
        return "LAW-" + cids[0]
    nums = sorted({k for k in keys if k.startswith(("num:", "fhp:"))})
    if nums:
        return "LAW-" + nums[0].replace(":", "")
    first = min(idx, key=lambda i: (recs[i]["year"], recs[i]["src"]))
    return "LAW-" + name_key(recs[first]["name"]).replace(" ", "-")


# ----------------------------------------------------------------------------
# build
# ----------------------------------------------------------------------------
def build():
    recs = load_records()
    pairs = load_match_pairs()
    groups, link_method, name_links = link(recs, pairs)
    web_years = sorted({r["year"] for r in recs if r["src"] == "web"})

    people, rows, problems = [], [], []
    used_ids = Counter()
    for idx in groups:
        pid = person_id(recs, idx)
        used_ids[pid] += 1
        if used_ids[pid] > 1:
            pid = f"{pid}-{used_ids[pid]}"
        by_year = defaultdict(lambda: defaultdict(list))
        for i in idx:
            by_year[recs[i]["year"]][recs[i]["src"]].append(i)

        notes = []
        keys = {k for i in idx for k in recs[i]["keys"]}
        cids = sorted(k[4:] for k in keys if k.startswith("cid:"))
        names = sorted({recs[i]["name"] for i in idx})
        if len(cids) > 1:
            notes.append("more than one computing ID")
        if any(i in name_links for i in idx):
            notes.append("linked by first + last name with compatible middle names (check)")
        if len({name_key(n) for n in names}) > 1:
            notes.append("name differs across listings")

        for y in sorted(by_year):
            d = by_year[y]
            for src in ("ureg", "web", "dir"):
                if len(d[src]) > 1:
                    problems.append(f"{pid} {y}: {len(d[src])} {src} listings ({', '.join(recs[i]['name'] for i in d[src])})")
                    notes.append(f"{len(d[src])} {src} listings in {y}")
            u = recs[d["ureg"][0]]["row"] if d["ureg"] else None
            w = recs[d["web"][0]]["row"] if d["web"] else None
            di = recs[d["dir"][0]]["row"] if d["dir"] else None
            in_ureg, in_web = bool(u), bool(w or di)
            row = {
                "person_id": pid, "year": y,
                "name": (w or di or u)["name"],
                "ureg_status": "listed" if u else ("not_listed" if y in UREG_YEARS else "no_source"),
                "web_status": "listed" if w else ("directory_only" if di else
                                                  ("not_listed" if y in web_years else "no_source")),
                "sources": "+".join(s for s, ok in (("ureg", u), ("web", w), ("directory", di)) if ok),
                "link_method": next((link_method[i] for i in d["ureg"] + d["web"] + d["dir"] if i in link_method),
                                    "name/ID" if in_ureg and in_web else ""),
                "ureg_name": u["name"] if u else "", "ureg_rank": u["rank"] if u else "",
                "ureg_faculty_type": u["faculty_type"] if u else "",
                "ureg_core_suggested": u["core_suggested"] if u else "",
                "ureg_titles": u["titles"] if u else "", "ureg_records": u["records"] if u else "",
                "ureg_source_url": u["source_url"] if u else "",
                "web_name": (w or di or {}).get("name", ""),
                "web_rank": (w or di or {}).get("rank", ""),
            }
            src_row = w or di or {}
            for f in WEB_FIELDS:
                if f != "rank":
                    row[f] = src_row.get(f, "")
            # the 2006 directory fills the office when the roster's profile has none (decision #33)
            row["office_source"] = "web" if w and w.get("office_number") not in MISSING else ""
            if di and (not w or w.get("office_number") in MISSING) and di.get("office_number") not in MISSING:
                row["office_number"], row["office_source"] = di["office_number"], "2006 directory"
            if di and not w:
                row["scope"], row["scope_source"] = di.get("scope", ""), di.get("scope_source", "")
            rows.append(row)

        yrs = {s: sorted({recs[i]["year"] for i in idx if recs[i]["src"] == s}) for s in ("ureg", "web", "dir")}
        all_years = sorted(by_year)          # this person's rows are the last len(all_years) appended
        people.append({
            "person_id": pid, "name": recs[max(idx, key=lambda i: (recs[i]["year"], recs[i]["src"] != "ureg"))]["name"],
            "name_variants": "; ".join(names),
            "first_year": all_years[0], "last_year": all_years[-1], "n_years": len(all_years),
            "ureg_years": span(yrs["ureg"]), "web_years": span(sorted(set(yrs["web"] + yrs["dir"]))),
            "computing_id": "; ".join(cids),
            "other_slugs": "; ".join(sorted(k[5:] for k in keys if k.startswith("slug:"))),
            "profile_ids": "; ".join(sorted(k for k in keys if k.startswith(("num:", "fhp:")))),
            "orcid": "; ".join(sorted(k[6:] for k in keys if k.startswith("orcid:"))),
            "ever_resident": "yes" if any(r["scope"] == "resident" for r in rows[-len(all_years):]) else "",
            "review_note": "; ".join(dict.fromkeys(notes)),
        })

    flag_possible_duplicates(people)
    OUT.mkdir(parents=True, exist_ok=True)
    rows.sort(key=lambda r: (r["year"], r["name"]))
    people.sort(key=lambda p: p["name"])
    write(OUT / "law_person_year.csv", rows)
    write(OUT / "law_people.csv", people)
    counts = year_counts(rows)
    write(OUT / "panel_counts.csv", counts)
    report(rows, people, counts, problems)


def span(years):
    """[2005, 2006, 2007, 2010] -> '2005-2007, 2010'."""
    out, start = [], None
    for i, y in enumerate(years):
        if start is None:
            start = y
        if i + 1 == len(years) or years[i + 1] != y + 1:
            out.append(str(start) if start == y else f"{start}-{y}")
            start = None
    return ", ".join(out)


def flag_possible_duplicates(people):
    """Different person_ids with the same first + last name (middle names differ or missing): flag both."""
    by = defaultdict(list)
    for p in people:
        for n in p["name_variants"].split("; "):
            fl = first_last(n)
            if fl:
                by[fl].append(p)
    for fl, ps in by.items():
        ids = {p["person_id"] for p in ps}
        if len(ids) > 1:
            for p in ps:
                others = sorted(ids - {p["person_id"]})
                note = f"possibly the same person as {', '.join(others)} (same first and last name)"
                p["review_note"] = "; ".join(x for x in (p["review_note"], note) if x)


def year_counts(rows):
    out = []
    for y in YEARS:
        ry = [r for r in rows if r["year"] == y]
        c = Counter(r["sources"] for r in ry)
        both = sum(v for k, v in c.items() if "ureg" in k and ("web" in k or "directory" in k))
        out.append({
            "year": y, "people": len(ry),
            "ureg_listed": sum(r["ureg_status"] == "listed" for r in ry),
            "web_listed": sum(r["web_status"] in ("listed", "directory_only") for r in ry),
            "both": both,
            "ureg_only": c.get("ureg", 0),
            "web_only": len(ry) - both - c.get("ureg", 0),
            "web_resident": sum(r["scope"] == "resident" for r in ry),
            "web_visiting": sum(r["scope"] == "visiting" for r in ry),
            "web_other_discipline": sum(r["scope"] == "other_discipline" for r in ry),
            "ureg_regular": sum(r["ureg_faculty_type"] == "regular" for r in ry),
            "ureg_core_suggested_yes": sum(r["ureg_core_suggested"] == "yes" for r in ry),
        })
    return out


def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def report(rows, people, counts, problems):
    print(f"{len(rows)} person-years, {len(people)} people -> {OUT}/law_person_year.csv, law_people.csv")
    print(f"{'year':>4} {'people':>6} {'ureg':>5} {'web':>5} {'both':>5} {'ureg only':>9} {'web only':>8} {'resident':>8}")
    for c in counts:
        print(f"{c['year']:>4} {c['people']:>6} {c['ureg_listed']:>5} {c['web_listed']:>5} {c['both']:>5} "
              f"{c['ureg_only']:>9} {c['web_only']:>8} {c['web_resident']:>8}")
    dup = Counter((r["person_id"], r["year"]) for r in rows)
    assert all(v == 1 for v in dup.values()), "more than one row for a person-year"
    flagged = [p for p in people if p["review_note"]]
    print(f"\nchecks: one row per person-year OK; {len(problems)} person-years with two listings in one source; "
          f"{len(flagged)} people flagged in law_people.csv review_note")
    for p in problems[:15]:
        print("  ", p)


if __name__ == "__main__":
    build()
