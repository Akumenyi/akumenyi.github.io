# Running and maintaining this site

Everything here is a static Jekyll site built by GitHub Pages. Day-to-day you only
touch three things: `_posts/` for writing, `_data/publications_manual.yml` for papers
the automation cannot see yet, and `_data/linkedin_manual.yml` for pinned posts.

---

## 1. Writing a blog post

1. Copy `_drafts/TEMPLATE.md` into `_posts/`.
2. Rename it `YYYY-MM-DD-a-short-slug.md`. The date sets the publication date and the URL
   (`2026-09-14-harmattan-and-aerosols.md` → `/blog/harmattan-and-aerosols/`).
3. Fill in the front matter — `title`, `summary`, `tags`, and optionally `image`.
4. Write in Markdown, commit, push. GitHub Pages rebuilds within a minute or two.

Tags become filter pills on `/blog/` automatically; reuse the same words and they group.
Posts also flow into the RSS feed at `/feed.xml` and onto the home page.

Keep something unfinished in `_drafts/` (no date in the filename) and it will not publish.
Preview drafts locally with `bundle exec jekyll serve --drafts`.

> The post currently in `_posts/` was written as a starting point when the site was rebuilt.
> Edit it, replace it, or delete the file.

---

## 2. Publications — automatic

`.github/workflows/refresh-research-data.yml` runs every day at 05:20 UTC and regenerates
`_data/publications.json`, which the publications page renders. It merges, in order of trust:

1. `_data/publications_manual.yml` — your curated record. **Wins on everything except the
   title of a paper the publisher has a record of** — see the note on titles below.
2. **OpenAlex**, filtered on ORCID `0000-0002-7887-6040` — picks up new papers and citation counts.
3. **Google Scholar** via SerpAPI — optional, see below.
4. The previous `publications.json` — so a failed fetch never deletes anything.

### Why ORCID and not your name

Surname matching is not precise enough here: several researchers publish under
"Quagraine", including co-authors on your own papers. Every candidate that does not
arrive with your ORCID attached must pass an explicit initials check in
`scripts/update_publications.py`, so only your work enters the record. Do not relax
that check — loosening it to a surname match will silently pull in other people's papers.

**The single most useful thing you can do is claim your ORCID record on every new paper.**
That is what makes the automation work.

### What the harvest filters out

OpenAlex indexes more than journal papers, so the sync drops:

- **works published before 2005** — ORCID records occasionally carry work mis-linked from an
  author-name collision, and the first run pulled in two 1960 soil-science papers this way.
  Change the floor with the `PUBLICATIONS_MIN_YEAR` environment variable;
- **peer-review comments, errata, corrections and supplementary material** — artefacts of the
  publishing process rather than publications;
- **duplicate records of one paper** — see below.

Anything dropped for the year rule is named in the workflow log.

### How duplicates are collapsed

Two records describe the same paper if they share **a DOI or a title**, and neither test alone
is enough:

- *same title, different DOI* — a Zenodo or Research Square deposit carries its own DOI
  alongside the version of record;
- *same DOI, different title* — a manuscript is routinely retitled between submission and
  publication, so an entry curated at submission and the publisher's record disagree.

Records are grouped over both keys and merged into one entry. The journal version always wins
on venue over a repository deposit, and the highest citation count in the group is kept.

### Open access

Every paper carries an **Open access** chip — linking to the PDF where one is known, plain text
otherwise. Open access is the default for this record, so nothing needs marking to get the chip.

Mark an exception in `_data/publications_manual.yml`:

```yaml
  open_access: false
```

OpenAlex's own `is_oa` flag is deliberately **not** used to override this. You know the licensing
of your own work, and a lag in OpenAlex's record would otherwise silently strip the marker from
papers that really are open.

### A note on titles

Where a curated entry and a publisher record share a DOI but disagree on the title, **the
publisher's title is used** — a title recorded at submission is simply out of date once the
paper is out. Everything else still comes from your curated entry: venue, author list, topics,
status. Each replacement is named in the workflow log, so you can see what changed and correct
the curated file if the publisher's version is somehow wrong.

### Adding something the automation cannot see

Under-review manuscripts, book chapters, anything without a DOI: add a block to
`_data/publications_manual.yml`. Pushing to `master` re-runs the workflow immediately, so it
appears without waiting for the next cron.

### Optional: real Google Scholar numbers

Google Scholar has no public API and blocks datacentre traffic, so the workflow reads it
through [SerpAPI](https://serpapi.com/google-scholar-author-api) when a key is available.
Without a key the site uses OpenAlex citation counts, which track Scholar closely — the
publications page states which source it used.

To enable it: **Settings → Secrets and variables → Actions → New repository secret**,
name `SERPAPI_API_KEY`, paste the key. Nothing else changes.

---

## 3. LinkedIn posts — automatic

LinkedIn does not offer a public read API for a member's own posts (the Posts API is behind
partner review), so the sync reads a feed URL that you control.

### Setting it up

1. Create an RSS/Atom/JSON feed of your LinkedIn activity. Any of these work:
   - **[RSS.app](https://rss.app/)** — paste your LinkedIn profile URL, it returns a feed URL. Easiest.
   - **[RSSHub](https://docs.rsshub.app/)** — self-hostable, no third party holding your data.
   - **Zapier / Make / n8n** — trigger on a new LinkedIn post, write a JSON Feed to a GitHub gist,
     and point at the gist's raw URL.
2. Add the URL as a repository secret named `LINKEDIN_FEED_URL`
   (**Settings → Secrets and variables → Actions**).
3. Done. Posts appear on `/updates/` and the home page within a day.

The parser understands RSS 2.0, Atom and JSON Feed, and pulls the activity URN out of post
URLs so posts can also render as native LinkedIn embeds.

### Without a feed

The section stays useful: it shows anything pinned in `_data/linkedin_manual.yml` plus a
"Follow on LinkedIn" card. To pin a post, paste its "Copy link to post" URL into that file.

### Native embeds

Set `linkedin_embed: true` in `_config.yml` to render each post as LinkedIn's own embed
iframe rather than a text card. Embeds are heavier and only work for public posts, which is
why they are off by default.

---

## 4. Warming stripes

Every page header carries a warming-stripes backdrop and a saturated stripe rule
along its bottom edge, and the home page shows a grid of member-state stripes. All of
them are ERA5 2 m temperature from Our World in Data. The dataset, the access date,
and the World-versus-land choice are in `README.md`.

### Changing which countries appear

Edit `_data/cvf_members.yml`. Each entry needs a `slug`, a `name`, and the OWID
`owid` entity name. `feature: true` puts it in the home-page grid. `generator:
era5-owid` is what the daily job rebuilds. A series with a gap is left on its
previous file and listed under `failures` in `_data/warming_stripes.json`.

**Please check the membership list.** It was seeded from widely reported CVF membership and
has not been verified against the Forum's roster.

### Changing which country a page uses

Set `stripes: ghana` in a page's front matter. Unknown or not-yet-rendered slugs fall back to
`stripes_default` in `_config.yml`. Current assignments:

| Page | Country |
|---|---|
| Home, media, “The view from the front line” | Ghana |
| Research | Bangladesh |
| Publications | Philippines |
| Blog index | Kenya |
| Projects | Malawi |
| Updates | Fiji |
| “Living in overshoot” | Vanuatu |
| Footer rule, 404, “Four years above the line” | World |

### The organisation logos

Both slots are filled: `assets/img/cvf-v20-logo.png` in the header brand mark and the
affiliation strip, `assets/img/nsf-ncar-logo.png` in the strip.

To replace either one, drop a new file at the same base name — `.svg`, `.png`, `.jpg` and
`.webp` all work and the site picks up whichever it finds, so no config change is needed.
SVG is worth using if you can get it: the current files came from screenshots, so they are
raster and will not sharpen further on high-density displays.

Delete a logo file and its slot falls back to a text wordmark rather than breaking.

The logo is never recoloured, cropped or redrawn. Because these marks carry dark text that
would disappear against the dark theme, the site presents them on a white plate with padding
and a hairline border, which is why a transparent background is fine and preferred.

### Using a photograph instead

Set `hero_image: /assets/img/your-photo.jpg` in a page's front matter and it replaces the
stripes wash in that page's header, dimmed and faded so the headline still leads. The stripe
rule along the bottom edge stays.

### Method

Each month's anomaly is the ERA5 mean minus the 1971–2000 mean of that calendar
month. A full year is the mean of its twelve monthly anomalies. 2026 does not
reach December, so its stripe is the mean of January through the last month in
the file, and the captions say so. Colour is ColorBrewer RdBu across ±2.6
standard deviations of that series' 1940–2000 annual anomalies. The °C figure
on each card is 2016–2025 minus 1940–1969.

```bash
python scripts/update_ghana_stripes.py
```

`scripts/warming_stripes.py` still knows how to draw a Berkeley Earth series, and
it leaves every `era5-owid` entry alone. It does not rewrite the file-level
source when it built nothing. `_berkeley/` is only used if a country is taken
off `generator: era5-owid` and pointed back at that archive.

## 5. Running the site locally

```bash
bundle install
bundle exec jekyll serve      # http://localhost:4000
bundle exec jekyll serve --drafts
```

To test the data scripts without waiting for the workflow:

```bash
pip install -r scripts/requirements.txt

python scripts/update_publications.py            # hits OpenAlex
python scripts/update_publications.py --offline  # rebuild from local files only
python scripts/update_linkedin.py --feed-url "https://…"
python scripts/update_bulletins.py
python scripts/watch_media_mentions.py
```

Both scripts leave the JSON untouched when nothing substantive changed, so they do not
generate empty commits.

---

## 6. Where things live

| Path | What it is |
|---|---|
| `_config.yml` | Site identity, navigation, profile links, the name-disambiguation text |
| `_data/bios.yml` | Press-kit biographies rendered on `/media/` |
| `_data/roles.yml` | Roles and service rendered on `/media/` |
| `_data/talks.yml` | Talks and speaking rendered on `/media/` |
| `_data/bulletins.yml` | Three newest CVF-V20 Science Bulletins; refreshed daily |
| `_data/media_candidates.yml` | Staging queue for unreviewed media mentions. Not published |
| `_data/publications_manual.yml` | **Curated publication record — edit this one** |
| `_data/publications.json` | Generated. Do not edit; the workflow overwrites it |
| `_data/linkedin_manual.yml` | Pinned LinkedIn posts |
| `_data/linkedin.json` | Generated |
| `_data/cvf_members.yml` | **Countries whose warming stripes are drawn** |
| `_data/warming_stripes.json` | Generated |
| `assets/img/stripes/` | Generated SVGs, one per country |
| `_posts/` | Blog posts |
| `_drafts/TEMPLATE.md` | Starting point for a new post |
| `_layouts/`, `_includes/` | Page templates |
| `assets/css/main.css` | All styling. Colours are CSS variables at the top |
| `assets/js/site.js` | Theme toggle, nav, hero animation, filters |
| `scripts/` | The data fetchers and the social-card generator |
| `.github/workflows/` | The daily refresh |
| `_archive/` | Superseded publication pages, kept for reference. Not published |

### Changing the look

The palette is the block of CSS variables at the top of `assets/css/main.css` — `--teal`,
`--azure`, `--violet` drive every gradient and accent on the site, in both light and dark
mode. Change those three and the whole site follows.
