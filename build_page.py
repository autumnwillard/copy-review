#!/usr/bin/env python3
"""Build the copy-review approval page from a COPY-REVIEW.md.

Usage (run with `python3 -I` so nothing in the cwd shadows the stdlib):

  python3 -I build_page.py REVIEW.md -o page.html [--json data.json]
      [--extra extra.json] [--applied A1,W2] [--title "Site copy review"]
  python3 -I build_page.py --data data.json -o page.html     # skip parsing
  --local          for a page opened as a file on this computer: no online saving,
                   no web fonts, decisions come back as pasted JSON
  --root PROJECT   resolve bare file names, correct line numbers, and flag
                   cards whose Current text is no longer in the file
                   (chip: "Text changed since review" / "Proposed text already in file")

Steps: parse REVIEW.md (format: review-format.md) -> data JSON -> merge
--extra / --applied -> inject into template.html -> write page.html.
--json writes the merged data so you can inspect or hand-fix it, then
rebuild with --data.

extra.json (all keys optional):
  {
    "meta":  {"title", "heading", "intro", "reviewId", "collection", "doc", "stripPrefix"},
    "theme": {"accent", "accentDark", "displayFont", "bodyFont", "displayWeight", "fontsHref"},
    "applied": {"A1": {"status": "applied"},
                "E2": {"status": "replaced", "live": "text now in the file"}},
    "items": {"W5": {"file": "src/data/work.ts", "line": 34, "note": "..."}},  # per-id overrides
    "add":   [ {full item objects, e.g. P1 proofreading cards} ],
    "drop":  ["W23"]
  }
Applied ids move out of the decision cards into the "Already applied" panel.
"""
import argparse
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TAGS = ("Must", "Should", "Could", "Proof", "Claim")
ITEM_RE = re.compile(r"^\*\*([A-Z]{1,3}\d+[a-z]?)\s*\[(%s)\]\*\*\s*(.*)$" % "|".join(TAGS))
FIELD_RE = re.compile(r"^\s*[-*]\s+(Current[^:]*|Proposed|Why|Note|File|Line|Live):\s*(.*)$", re.I)
QUOTES = ('"', "“", "”")


# ---------------------------------------------------------------- markdown
def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", lambda m: "<code>%s</code>" % m.group(1), s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)
    s = re.sub(r"==(.+?)==", r"<mark>\1</mark>", s)
    return s


def md_to_html(text):
    """Small Markdown subset: paragraphs, - lists, 1. lists, pipe tables, inline marks."""
    out, lines, i = [], text.strip("\n").split("\n"), 0
    while i < len(lines):
        ln = lines[i]
        if not ln.strip() or re.match(r"^-{3,}\s*$", ln):
            i += 1
            continue
        if ln.lstrip().startswith("|"):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.match(r"^:?-{2,}:?$", c) for c in cells if c):
                    rows.append(cells)
                i += 1
            if rows:
                head, body = rows[0], rows[1:]
                t = ['<div class="table-wrap"><table class="ctx-table"><thead><tr>']
                t += ['<th scope="col">%s</th>' % inline(c) for c in head]
                t.append("</tr></thead><tbody>")
                for r in body:
                    t.append("<tr>" + "".join("<td>%s</td>" % inline(c) for c in r) + "</tr>")
                t.append("</tbody></table></div>")
                out.append("".join(t))
            continue
        m = re.match(r"^(\s*)([-*]|\d+\.)\s+", ln)
        if m:
            ordered = m.group(2)[0].isdigit()
            items = []
            while i < len(lines):
                m2 = re.match(r"^\s*([-*]|\d+\.)\s+(.*)$", lines[i])
                if m2 and (m2.group(1)[0].isdigit()) == ordered:
                    items.append(m2.group(2))
                elif lines[i].startswith("  ") and lines[i].strip() and items:
                    items[-1] += " " + lines[i].strip()
                else:
                    break
                i += 1
            tag = "ol" if ordered else "ul"
            out.append("<%s>%s</%s>" % (tag, "".join("<li>%s</li>" % inline(x) for x in items), tag))
            continue
        para = []
        while i < len(lines) and lines[i].strip() and not re.match(r"^\s*([-*]|\d+\.)\s+|^\s*\|", lines[i]):
            para.append(lines[i].strip())
            i += 1
        out.append("<p>%s</p>" % inline(" ".join(para)))
    return "".join(out)


# ---------------------------------------------------------------- values
def plain(s):
    """Drop Markdown emphasis marks from short prose shown as plain text (why, note)."""
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    return re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", s)


def unquote(v):
    """Return (text, is_quoted, trailer). Strips one pair of outer quotes."""
    v = v.strip()
    if len(v) >= 2 and v[0] in QUOTES and v[-1] in QUOTES and not re.search(r'["”]\s*\+\s*["“]', v):
        return v[1:-1].replace('\\"', '"'), True, ""
    m = re.match(r'^["“](.*)["”]\s*(\(.*\))\.?$', v)
    if m:
        return m.group(1).replace('\\"', '"'), True, m.group(2)
    return v.replace('\\"', '"'), False, ""


def classify(proposed, quoted):
    low = proposed.strip().lower()
    if quoted:
        return "text"
    if re.match(r"^keep\.?$", low) or low == "keep as is.":
        return "keep"
    first = re.split(r"(?<=\.)\s", proposed.strip(), maxsplit=1)[0]
    if low.startswith("cut") and '"' not in first and "“" not in first:
        return "cut"
    return "instruction"


def first_line_no(loc):
    m = re.search(r"\blines?\s+(\d+)", loc or "")
    return int(m.group(1)) if m else None


EXTS = {"astro", "md", "mdx", "markdown", "ts", "tsx", "js", "jsx", "mjs", "cjs", "html", "htm", "css", "scss",
        "py", "json", "yaml", "yml", "toml", "txt", "rb", "erb", "go", "vue", "svelte", "liquid", "njk", "php",
        "swift", "kt", "java", "cs", "rs", "tex", "rst", "adoc", "csv", "xml", "svg", "hbs", "ejs"}


def paths_in(s):
    return [p for p, ext in re.findall(r"`([^`\s]+\.([A-Za-z0-9]{1,8}))`", s or "") if ext.lower() in EXTS]


def resolve_file(loc, group_paths):
    for p in paths_in(loc):
        for g in group_paths:
            if g == p or g.endswith("/" + p):
                return g
        return p
    return group_paths[0] if group_paths else None


# ---------------------------------------------------------------- parse
def split_sections(md):
    pre, sections, cur = [], [], None
    for ln in md.split("\n"):
        m = re.match(r"^##\s+(?:\d+\.\s*)?(.+?)\s*$", ln)
        if m and not ln.startswith("###"):
            cur = {"title": m.group(1), "lines": []}
            sections.append(cur)
        elif cur is None:
            pre.append(ln)
        else:
            cur["lines"].append(ln)
    return pre, sections


def section_kind(title):
    t = title.lower()
    for key, words in (("verdict", ("verdict",)), ("redundancy", ("redundan",)),
                       ("edits", ("edit", "page-by-page", "page by page")),
                       ("proof", ("proofread",)), ("claims", ("claim",))):
        if any(w in t for w in words):
            return key
    return "other"


def clean_group(name):
    name = re.sub(r"^(case study|page|file)\s*\d*\s*:\s*", "", name, flags=re.I)
    paths = paths_in(name)
    name = re.sub(r"\s*\([^)]*\)\s*$", "", name).strip()
    return name, paths


def parse_items(lines, default_group, default_tag=None):
    """Return (items, leftover_lines). leftover = lines that aren't part of an item."""
    items, leftover = [], []
    group, gpaths, cur = default_group, [], None

    def close():
        nonlocal cur
        if cur:
            items.append(finish(cur, group_of[id(cur)], gpaths_of[id(cur)]))
        cur = None

    group_of, gpaths_of = {}, {}
    for ln in lines:
        h = re.match(r"^###\s+(.+?)\s*$", ln)
        if h:
            close()
            group, gpaths = clean_group(h.group(1))
            continue
        m = ITEM_RE.match(ln.strip())
        if m:
            close()
            cur = {"id": m.group(1), "tag": m.group(2), "head": m.group(3).strip(), "fields": {}, "extra": []}
            group_of[id(cur)], gpaths_of[id(cur)] = group, list(gpaths)
            continue
        if cur is not None:
            f = FIELD_RE.match(ln)
            if f:
                key = f.group(1).lower()
                key = "current" if key.startswith("current") else key
                if key in cur["fields"] and key == "current":
                    cur["fields"][key] += " / " + f.group(2).strip()
                else:
                    cur["fields"][key] = f.group(2).strip()
                cur["last"] = key
            elif ln.strip():
                if re.match(r"^\s{2,}\S", ln) and cur.get("last"):
                    cur["fields"][cur["last"]] += " " + ln.strip()
                elif re.match(r"^\s*[-*]\s+", ln):
                    cur["extra"].append(re.sub(r"^\s*[-*]\s+", "", ln).strip())
                else:  # a plain paragraph ends the item
                    close()
                    leftover.append(ln)
            continue
        leftover.append(ln)
    close()
    return items, leftover


def finish(c, group, gpaths):
    f, head = c["fields"], c["head"]
    note = None
    if "proposed" not in f:
        # single-line form: **D1 [Could]** loc: "X" → "Y". Why...
        m = re.match(r'^(.*?):\s*["“](.+?)["”]\s*(?:→|->)\s*["“](.+)["”]\.?\s*(.*)$', head)
        if m and "current" not in f:
            head, f["current"], f["proposed"] = m.group(1), '"%s"' % m.group(2), '"%s"' % m.group(3)
            f.setdefault("why", m.group(4))
        else:
            f.setdefault("proposed", " ".join(c["extra"]) or head)
            c["extra"] = []
    cur_txt, cur_q, cur_trailer = unquote(f.get("current", ""))
    prop_txt, prop_q, trailer = unquote(f.get("proposed", ""))
    kind = classify(prop_txt, prop_q)
    notes = [x for x in (cur_trailer and "Current text context: " + cur_trailer, trailer and "Review also says: " + trailer, f.get("note"), " ".join(c["extra"]) or None) if x]
    note = " ".join(notes) or None
    loc = head
    file_ = f.get("file") or resolve_file(loc, gpaths)
    line = int(f["line"]) if f.get("line", "").isdigit() else first_line_no(loc)
    if not cur_txt and kind == "text":
        kind = "instruction"
    return {
        "why": plain(f.get("why", "")), "note": plain(note) if note else None,
        "id": c["id"], "tag": c["tag"], "group": group, "file": file_, "loc": loc,
        "current": cur_txt, "currentIsText": bool(cur_q), "proposed": prop_txt, "kind": kind,
        "stale": False, "live": f.get("live") or None, "line": line,
    }


def parse_review(md):
    pre, sections = split_sections(md)
    data = {"meta": {}, "sections": [], "items": [], "musts": []}
    pre_text = "\n".join(pre)
    t = re.search(r"^#\s+(.+)$", pre_text, re.M)
    if t:
        data["meta"]["heading"] = t.group(1).strip()
    d = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", pre_text)
    if d:
        data["meta"]["date"] = d.group(1)
    labels = {"verdict": "Top-line verdict", "redundancy": "Redundancy map",
              "proof": "Proofreading notes", "claims": "Claims check"}
    subs = {"redundancy": "which repeated ideas to keep, and where",
            "claims": "numbers verified; sentences that say more than the source"}
    for s in sections:
        kind = section_kind(s["title"])
        if kind == "edits":
            items, _ = parse_items(s["lines"], "General")
            data["items"] += items
            continue
        default_group = {"proof": "Proofreading", "claims": "Claims check"}.get(kind, s["title"])
        items, leftover = parse_items(s["lines"], default_group)
        data["items"] += items
        body = "\n".join(leftover)
        if not body.strip():
            continue
        sub = subs.get(kind, "")
        if kind == "verdict":
            n = len([l for l in leftover if re.match(r"^\s*[-*]\s+", l)])
            sub = ("the reviewer's %d big-picture note%s" % (n, "" if n == 1 else "s")) if n else ""
        if kind == "proof":
            sub = "full section; discrete fixes are cards below" if items else "consistency notes from the reviewer"
        data["sections"].append({"key": kind, "title": labels.get(kind, s["title"]), "sub": sub, "html": md_to_html(body)})
    return data


# ---------------------------------------------------------------- verify against files
SKIP_DIRS = {".git", "node_modules", "dist", "build", ".astro", ".next", "vendor", "__pycache__", ".venv"}


def _norm(s):
    s = re.sub(r"<[^>]+>|==|\*\*|[*_`]", "", s)
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace('\\"', '"')
    return re.sub(r"\s+", " ", s).strip()


def verify_files(data, root):
    """Resolve bare file names under root, fix line numbers, flag current text that is no longer there."""
    index = {}
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS and not (d.startswith(".") and d != ".notes")]
        for fn in fns:
            index.setdefault(fn, []).append(os.path.relpath(os.path.join(dp, fn), root))
    missing = []
    for it in data["items"]:
        f = it.get("file")
        if f and not os.path.isfile(os.path.join(root, f)):
            cands = [c for c in index.get(os.path.basename(f), []) if c.endswith(f)]
            if len(cands) == 1:
                it["file"] = f = cands[0]
        if not (f and it.get("currentIsText") and it.get("current")):
            continue
        path = os.path.join(root, f)
        if not os.path.isfile(path):
            continue
        lines = [_norm(l) for l in open(path, encoding="utf-8", errors="replace").read().split("\n")]
        words = _norm(it["current"]).strip("…. ").split(" ")
        probe = " ".join(words[:7]) if len(words) > 7 else " ".join(words)
        if probe.startswith("…"):
            probe = probe.lstrip("…")
        hits = [i + 1 for i, l in enumerate(lines) if probe and probe in l]
        if hits:
            near = it.get("line") or hits[0]
            it["line"] = min(hits, key=lambda h: abs(h - near))
        else:
            missing.append(it["id"])
            it["stale"] = True
            if it.get("kind") == "text" and it.get("proposed"):
                pw = _norm(it["proposed"]).strip("…. ").split(" ")
                pprobe = " ".join(pw[:7]).lstrip("…")
                if pprobe and any(pprobe in l for l in lines):
                    it["inFile"] = "proposed"
    if missing:
        print("note: current text not found (changed, applied, or quoted loosely): %s" % ", ".join(missing), file=sys.stderr)
    return data


# ---------------------------------------------------------------- merge + build
def merge_extra(data, extra, applied_ids):
    data.setdefault("meta", {}).update(extra.get("meta", {}))
    data["theme"] = {**data.get("theme", {}), **extra.get("theme", {})}
    by = {it["id"]: it for it in data["items"]}
    for iid, ov in extra.get("items", {}).items():
        if iid in by:
            by[iid].update(ov)
        else:
            print("warning: override for unknown id %s" % iid, file=sys.stderr)
    data["items"] += extra.get("add", [])
    drop = set(extra.get("drop", []))
    applied = dict(extra.get("applied", {}))
    for iid in applied_ids:
        applied.setdefault(iid, {"status": "applied"})
    musts, keep = list(data.get("musts", [])), []
    for it in data["items"]:
        if it["id"] in drop:
            continue
        if it["id"] in applied:
            a = applied.pop(it["id"])
            musts.append({"id": it["id"], "group": it["group"], "loc": it["loc"], "current": it["current"],
                          "proposed": it["proposed"], "why": it["why"], "status": a.get("status", "applied"),
                          "live": a.get("live")})
            continue
        keep.append(it)
    for iid in applied:
        print("warning: applied id %s not found in review" % iid, file=sys.stderr)
    data["items"], data["musts"] = keep, musts
    return data


def finalize_meta(data, title):
    meta = data.setdefault("meta", {})
    if title:
        meta["title"] = title
    meta.setdefault("title", "Copy review")
    meta.setdefault("heading", meta["title"])
    if "intro" not in meta:
        when = " from the %s copy review" % meta["date"] if meta.get("date") else " from the copy review"
        rem = "remaining " if data.get("musts") else ""
        meta["intro"] = ("Every %sedit%s, grouped by page. Decide each one; your choices save "
                         "as you go, so you can stop and pick up later." % (rem, when))
    meta.setdefault("reviewId", re.sub(r"[^a-z0-9]+", "-", (meta["title"] + "-" + meta.get("date", "")).lower()).strip("-"))
    meta.setdefault("collection", "copy_review")
    meta.setdefault("doc", "decisions")
    if "stripPrefix" not in meta:
        files = [it["file"] for it in data["items"] if it.get("file") and "/" in it["file"]]
        pre = os.path.commonpath(files) if len(files) > 1 else ""
        # keep the last meaningful folder so paths stay recognizable
        meta["stripPrefix"] = (pre + "/") if pre and all(f.startswith(pre + "/") for f in files) else ""
    return data


def head_extra(theme, local=False):
    theme = dict(theme or {})
    if local:
        theme["fontsHref"] = ""  # a local page contacts nothing
    parts = []
    href = theme.get("fontsHref", "https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,700&family=Source+Sans+3:ital,wght@0,400;0,600;0,700;0,800;1,400&display=swap")
    if href:
        if not href.startswith("https://fonts.googleapis.com/"):
            sys.exit("fontsHref must be a fonts.googleapis.com URL (artifact CSP)")
        parts.append('<link rel="preconnect" href="https://fonts.googleapis.com">')
        parts.append('<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>')
        parts.append('<link rel="stylesheet" href="%s">' % html.escape(href))
    light, dark = [], []
    for key, var in (("displayFont", "--font-display"), ("bodyFont", "--font-body"), ("displayWeight", "--display-weight")):
        if theme.get(key):
            light.append("%s: %s;" % (var, theme[key]))
    if theme.get("accent"):
        light.append("--accent: %s;" % theme["accent"])
        dark.append("--accent: %s;" % theme.get("accentDark", theme["accent"]))
    css = ""
    if light:
        css += ":root { %s }\n" % " ".join(light)
    if dark:
        css += '@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { %s } }\n' % " ".join(dark)
        css += ':root[data-theme="dark"] { %s }\n' % " ".join(dark)
    if css:
        if re.search(r"</|[<>]", css):
            sys.exit("theme values may not contain < or >")
        parts.append("<style>\n%s</style>" % css)
    return "\n".join(parts)


def build_html(data, template_path):
    tpl = open(template_path, encoding="utf-8").read()
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")
    out = tpl.replace("{{TITLE}}", html.escape(data["meta"]["title"]))
    out = out.replace("{{HEAD_EXTRA}}", head_extra(data.get("theme"), bool(data["meta"].get("local"))))
    out = out.replace("{{DATA}}", blob)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("review", nargs="?", help="COPY-REVIEW.md")
    ap.add_argument("-o", "--out", required=True, help="output HTML path")
    ap.add_argument("--json", help="also write the merged data JSON here")
    ap.add_argument("--data", help="build from an existing data JSON instead of parsing")
    ap.add_argument("--extra", help="extra.json with meta/theme/applied/items/add/drop")
    ap.add_argument("--applied", default="", help="comma-separated ids already applied as proposed")
    ap.add_argument("--local", action="store_true", help="build a page to open as a local file instead of publishing")
    ap.add_argument("--title", help="page title (2-4 word name)")
    ap.add_argument("--root", help="project root: resolve bare file names, fix line numbers, flag current text not found")
    ap.add_argument("--template", default=os.path.join(HERE, "template.html"))
    a = ap.parse_args()
    if a.data:
        data = json.load(open(a.data, encoding="utf-8"))
    elif a.review:
        data = parse_review(open(a.review, encoding="utf-8").read())
    else:
        ap.error("give a review file or --data")
    if a.root and not a.data:
        data = verify_files(data, a.root)
    extra = json.load(open(a.extra, encoding="utf-8")) if a.extra else {}
    applied = [x.strip() for x in a.applied.split(",") if x.strip()]
    if extra or applied or not a.data:
        data = merge_extra(data, extra, applied)
    data = finalize_meta(data, a.title)
    data["meta"]["local"] = a.local
    ids = [it["id"] for it in data["items"]] + [m["id"] for m in data["musts"]]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        print("warning: duplicate ids: %s" % ", ".join(dup), file=sys.stderr)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write(build_html(data, a.template))
    from collections import Counter
    tags = Counter(it["tag"] for it in data["items"])
    kinds = Counter(it["kind"] for it in data["items"])
    print("wrote %s: %d cards (%s), kinds %s, %d already applied, %d context sections" % (
        a.out, len(data["items"]), ", ".join("%s %d" % kv for kv in tags.items()),
        dict(kinds), len(data["musts"]), len(data.get("sections", []))))


if __name__ == "__main__":
    main()
