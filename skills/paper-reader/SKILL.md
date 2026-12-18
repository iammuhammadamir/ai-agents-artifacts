---
name: paper-reader
description: Turn a research paper into something quick and clear to read. Rewrites the paper in plain, concise words without losing its ideas or numbers, builds a local HTML site with the rewrite as the home page and our own explanations, notes and animations as linked sub-pages, and lets the reader select text and leave comments that the agent can read and answer. Use whenever the user gives a paper (PDF, arXiv link or text) and wants to read, understand, simplify, rewrite, summarise in depth or explore it, asks to add an explainer or notes page to a paper site, or says "check my comments" about one.
---

# Paper reader

Papers are wordy and often unclear. The reader wants to understand one properly without reading the
raw version. You produce three things, in this order:

1. **The rewrite**: the whole paper, shorter and simpler, with its ideas and numbers intact.
2. **The site**: the rewrite as the home page, our own pages nested under the sections they explain.
3. **The conversation**: the reader comments on the text, you answer and add pages as questions come up.

`SKILL` below means the folder holding this file. Run its scripts from there; don't copy them.

## Set up

Make a site folder where the user wants it (default `docs/papers/<short-name>/` in a project):

```
<site>/
  original.pdf     the raw paper
  paper.md         the rewrite, the only source of the home page
  pages.json       list of our own pages
  pages/           our pages: .md for notes, .html for interactive explainers
  figures/         images, always referenced as figures/x.png
  index.html       built, never edit by hand
  comments.json    the reader's comments, created on first use
```

If it isn't clear from the conversation, ask once what the reader wants from the paper (their goal or
project). It decides which takeaways matter later. If they have no goal in mind, carry on without one.

You need Python 3, `pandoc`, and `pdftotext`/`pdftoppm` (poppler). If one is missing, say so and ask
before installing anything.

## Step 1: Rewrite the paper

Read all of it, including the appendix and supplementary: settings and caveats often live only there.
Look at the pages as images for figures, tables and formulas, because text extraction garbles them.

**Keep:** every idea, design choice and the reason given for it, every result table in full, the
training and test setup, limitations, and the formulas that define the method.
**Cut:** hype, repetition, related-work tours, and sentences that only announce other sentences. Keep
earlier work only where it is needed to see what is new.

How to write it:

- Use short sentences and common words. Explain a term in plain words the first time it appears, and
  use the same term every time after that.
- Say what something does and why it is there before how it works.
- After each formula, say what each symbol is and what the formula does.
- Introduce each table with one plain sentence on what it shows. Replace cryptic labels such as
  "(500k gallery, supplementary)" with a sentence the reader can follow.
- Say under a group of tables what they show, including where the method does *not* win.
- For each dataset, give what the paper says. Add an "Our notes" column with its source and kind
  (who made it, what the items are, roughly how many) if you can verify that.
- Include a figure only if words can't replace it. Crop it from the PDF into `figures/`.

Keep the paper and our own views apart, so the reader always knows who is speaking. `paper.md` holds
what the paper says. Anything from us is either labelled as ours or on a sub-page.

Default outline; bend it to fit the paper, and number the headings:

```
# <Name>, rewritten
(full title, authors, venue, link to the original; what the metrics mean)
## 1. The idea in one paragraph
## 2. How it works          (one ### per part)
## 3. Training              (data, objective, settings)
## 4. How it is tested      (test sets, protocol)
## 5. Main results
## 6. Ablations             (one ### per table)
## 7. Other things it can do
## 8. Limitations, as stated by the authors
## 9. Unclear or inconsistent points in the paper
```

The last section is worth real effort: missing settings, numbers that disagree, claims the tables
don't support, test sets used to pick settings. Point to where each one is.

### Check it

A clear rewrite that is wrong is worse than the original, because the reader won't go back to check.

1. Run `python3 SKILL/scripts/check_numbers.py <site>`. It lists numbers in the rewrite that aren't in
   the PDF, and decimals in the PDF that aren't in the rewrite. Look at each one; many are harmless
   (values read off a plot, our own notes, differences the paper prints beside a score).
2. Compare every table and formula with the page image, cell by cell.
3. Go through the paper section by section and ask what idea is missing from the rewrite.
4. If you can start a second agent, have it compare `paper.md` with the PDF for wrong, missing or
   unsupported statements. Don't tell it what you expect. Check its findings before applying them.

## Step 2: Build the site

```
python3 SKILL/scripts/build.py <site>          # writes index.html
python3 SKILL/scripts/build.py <site> --ids    # section ids that pages can hang under
```

`pages.json` lists our pages:

```json
[
  {"id": "three-branches", "title": "Why three branches", "parent": "location-encoder", "file": "pages/three_branches.html"},
  {"id": "data-notes", "title": "What the data looks like", "parent": "data", "also": ["test-sets"], "file": "pages/data_notes.md"}
]
```

`parent` is a section id, or another page's id to nest deeper. `also` links the page from more
sections. The build adds the links under the headings, the contents list and the breadcrumbs, and stops
if a link or image is missing. In `.md` pages, link to a paper section with `[6.2](#section-id)`.

Start with the rewrite plus one page, **"What this means for us"**: the few takeaways that matter for
the reader's goal, each linked to its section, and what is safe to skip. Leave it out if there is no
goal. Then suggest two or three explainers for the hardest parts and let the reader choose. Pages made
before anyone asked tend to explain the wrong thing.

### Writing sub-pages

- One idea per page. Short and focused, most important first.
- Build intuition first: an everyday comparison, a small worked example, a picture. Leave out formulas
  and the paper's scores unless the question is about them.
- For anything with steps or movement, make an interactive page from `SKILL/assets/explainer.html`,
  showing one change per step. Use the method's real values where you can get them.
- Say how sure you are when a claim is ours: measured, judged by eye, or a guess.
- Pages hold what we know now. When something turns out wrong, fix it; don't keep a list of old
  mistakes or a section of facts that don't matter.

Look at the result in a browser if you can: home page, one sub-page, and each step of an interactive page.

## Step 3: Comments

```
python3 SKILL/scripts/comments.py <site>                   # serve; prints the address
python3 SKILL/scripts/comments.py <site> list              # open comments (--all for every one)
python3 SKILL/scripts/comments.py <site> reply c3 "text"   # answer; shows up in the page
```

Run the server in the background and give the reader the address and the command to restart it. They
select text, press Comment and write. On a remote machine they must forward the port first
(`ssh -L 8765:localhost:8765 <machine>`). Opening `index.html` as a file works for reading, but not for
comments.

When the reader says "check my comments":

- List them, answer each one in the page with `reply`, and give a short version in chat with their
  question beside each answer.
- If they state a view, say whether you agree and why. Don't just confirm it.
- If an answer needs a picture or more than a paragraph, make a sub-page and link to it in the reply.
- If the text confused them, fix the text too.
- Leave resolving and deleting to the reader. Those notes are theirs, for when they read it again.

Comments find their place by the quoted text. If you change a sentence someone commented on, the
comment stays but loses its highlight, so avoid needless rewording of commented text.

## Ground rules

- Everything stays local. Don't publish the site, the paper or the comments anywhere unless the reader
  asks.
- When finished, say what you built and where, what you checked, and anything you could not verify.
