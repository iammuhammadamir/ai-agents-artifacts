"""Build SITE/index.html from SITE/paper.md (home page) and SITE/pages.json (our own pages).

  python3 build.py SITE            build
  python3 build.py SITE --ids      list the heading ids that pages can hang under
Needs pandoc: on PATH, in $PANDOC, or at bin/pandoc beside this skill's SKILL.md.
"""
import html, json, os, re, shutil, subprocess, sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
if len(sys.argv) < 2: sys.exit(__doc__)
SITE = Path(sys.argv[1]).resolve()
PANDOC = os.environ.get("PANDOC") or shutil.which("pandoc") or str(SKILL / "bin/pandoc")
if not Path(PANDOC).exists(): sys.exit("pandoc not found. Install it (pandoc.org/installing), or `pip install pypandoc_binary` and set $PANDOC.")
if not (SITE / "paper.md").exists(): sys.exit(f"no paper.md in {SITE}")

def need(ok, msg):
    if not ok: sys.exit("build stopped: " + msg)

def render(path, prefix=""):
    r = subprocess.run([PANDOC, str(path), "-f", "markdown", "-t", "html5", "--mathml", "--wrap=none", f"--id-prefix={prefix}"],
                       check=True, capture_output=True, text=True)
    if r.stderr: print(path.name, r.stderr, file=sys.stderr)
    return r.stdout.replace("<table", '<div class="tw"><table').replace("</table>", "</table></div>")

plain = lambda s: html.unescape(re.sub("<.*?>", "", s)).strip()
paper = render(SITE / "paper.md")
heads = [(l, i, plain(t)) for l, i, t in re.findall(r'<h([23]) id="([^"]+)">(.*?)</h\1>', paper, re.S)]
ids = {i: t for _, i, t in heads}
if "--ids" in sys.argv:
    for l, i, t in heads: print("  " * (int(l) - 2) + f"{i}    ({t})")
    sys.exit()
h1 = re.search(r"<h1[^>]*>(.*?)</h1>", paper, re.S)
need(h1, "paper.md needs one '# Title' line")
title = plain(h1[1])

PAGES = json.loads((SITE / "pages.json").read_text()) if (SITE / "pages.json").exists() else []
by_id = {p["id"]: p for p in PAGES}
need(len(by_id) == len(PAGES), "two pages share an id")
for p in PAGES:
    need(re.fullmatch(r"[a-z][a-z0-9-]*", p["id"]) and p["id"] != "home", f"bad page id {p['id']!r}: use lowercase words and hyphens")
    need(p["id"] not in ids, f"page id {p['id']} is also a heading id, rename the page")
    need((SITE / p["file"]).exists(), f"missing file {p['file']}")
    for a in [p["parent"], *p.get("also", [])]: need(a in ids or a in by_id, f"page {p['id']}: unknown parent {a} (see --ids)")
    seen, a = {p["id"]}, p["parent"]
    while a in by_id:
        need(a not in seen, f"page {p['id']} is nested under itself"); seen.add(a); a = by_id[a]["parent"]

def notes(parent):
    ps = [p for p in PAGES if p["parent"] == parent or parent in p.get("also", [])]
    li = "".join(f'<li><a href="#{p["id"]}">{html.escape(p["title"])}</a></li>' for p in ps)
    return f'<aside class="notes"><span>Our notes on this section</span><ul>{li}</ul></aside>' if ps else ""

def subnav(parent):
    out = ""
    for p in PAGES:
        if p["parent"] == parent:
            kids = subnav(p["id"])
            out += f'<li class="own"><a href="#{p["id"]}">{html.escape(p["title"])}</a>' + (f"<ul>{kids}</ul>" if kids else "") + "</li>"
    return out

nav, first = "", True
for lvl, hid, text in heads:
    link = f'<li><a href="#{hid}">{html.escape(text)}</a><ul>{subnav(hid)}'
    if lvl == "2":
        nav += ("" if first else "</ul></li>") + link; first = False
    elif subnav(hid) and not first:
        nav += link + "</ul></li>"
nav = (nav + ("" if first else "</ul></li>")).replace("<ul></ul>", "")

def crumbs(p):
    trail, a = [], p["parent"]
    while a in by_id: trail.insert(0, (a, by_id[a]["title"])); a = by_id[a]["parent"]
    trail.insert(0, (a, ids[a]))
    return f'<nav class="crumbs" aria-label="Breadcrumb"><a href="#home">{html.escape(title)}</a>' + "".join(f' <span>/</span> <a href="#{i}">{html.escape(t)}</a>' for i, t in trail) + "</nav>"

paper = re.sub(r'<h([23]) id="([^"]+)">.*?</h\1>', lambda m: m[0] + notes(m[2]), paper, flags=re.S)
views = f'<article data-view="home">{paper}</article>'
for p in PAGES:
    if p["file"].endswith(".md"):
        body = render(SITE / p["file"], p["id"] + "-") + notes(p["id"])
        # pandoc prefixes links too; links to paper sections or other pages must stay unprefixed
        body = re.sub(rf'href="#{p["id"]}-([^"]+)"', lambda m: f'href="#{m[1]}"' if m[1] in ids or m[1] in by_id else m[0], body)
        views += f'<article data-view="{p["id"]}" hidden>{crumbs(p)}{body}</article>'
    else:
        views += f'<section class="framed" data-view="{p["id"]}" hidden>{crumbs(p)}{notes(p["id"])}<iframe data-src="{html.escape(p["file"])}" title="{html.escape(p["title"])}"></iframe></section>'

js = (SKILL / "assets/comments.js").read_text().replace('"__SERVE__"', json.dumps(f"python3 {SKILL / 'scripts/comments.py'} {SITE}"))
page = (SKILL / "assets/template.html").read_text()
for k, v in {"{{TITLE}}": html.escape(title), "{{NAV}}": nav, "{{VIEWS}}": views, "{{COMMENTS_JS}}": js}.items(): page = page.replace(k, v)
known = set(re.findall(r'(?:id|data-view)="([^"]+)"', nav + views)) | {"home"}
need(not (b := [x for x in re.findall(r'href="#([^"]+)"', nav + views) if x not in known]), f"links that go nowhere: {b}")
need(not (b := [x for x in re.findall(r'<img[^>]* src="([^"]+)"', views) if not x.startswith(("data:", "http")) and not (SITE / x).exists()]), f"missing images (paths are relative to the site folder): {b}")
(SITE / "index.html").write_text(page)
print("wrote", SITE / "index.html", f"({len(heads)} sections, {len(PAGES)} pages)")
