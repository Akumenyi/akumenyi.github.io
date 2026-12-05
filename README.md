# akumenyi.github.io

Personal academic site of **Kwesi A. Quagraine, PhD** — Chief Scientist of the Climate Vulnerable
Forum and V20 (CVF-V20), and Visiting Scientist at the NSF National Center for Atmospheric Research
(NSF-NCAR), Boulder, Colorado.

Live at **[akumenyi.github.io](https://akumenyi.github.io)**.

## What is here

A static Jekyll site with three things that keep themselves up to date:

- **Publications** — regenerated daily from ORCID-matched records on OpenAlex, with citation
  counts from Google Scholar where a SerpAPI key is configured. Searchable and filterable.
- **LinkedIn activity** — mirrored from a feed URL into `/updates/` and the home page.
- **Blog** — plain Markdown in `_posts/`, with tag filtering and an RSS feed.

- **Warming stripes** — ERA5 2 m temperature for the CVF members on the site, plus
  the World mean, rendered as page backdrops and a home-page grid. See below.

Everything else — research, projects, CV — is hand-written content in Markdown.

## Stack

Jekyll on GitHub Pages (no custom build step), a self-contained theme in `_layouts/`,
`_includes/` and `assets/css/main.css`, and two Python fetchers in `scripts/` driven by a
scheduled GitHub Action. No JavaScript framework; the site works with JS disabled, minus the
filters and the animated hero.

## Maintaining it

See **[SETUP.md](SETUP.md)** — how to publish a post, how to add a paper the automation
cannot see, and how to connect the LinkedIn feed.

```bash
bundle install
bundle exec jekyll serve
```

## Warming stripes

Every stripe on the site is one series: **ECMWF ERA5** monthly averaged 2 m
temperature, published by Our World in Data as `temperature_2m` (indicator
1357410). Countries are the latitude-weighted land mean inside the national
border. A series is drawn only when every month from January 1940 through the
latest month in the file is present. Nothing is filled in.

| | |
|---|---|
| Dataset | ERA5 monthly averaged data on single levels from 1940 to present, 2 m temperature. Copernicus Climate Change Service. |
| Chart | https://ourworldindata.org/grapher/average-monthly-surface-temperature |
| CSV | https://ourworldindata.org/grapher/average-monthly-surface-temperature.csv?v=1&csvType=full&useColumnShortNames=true |
| Copernicus | https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-monthly-means |
| OWID updated | 2026-11-11 |
| Accessed | 2026-12-05 |
| Citation | Contains modified Copernicus Climate Change Service information (2026) — with major processing by Our World in Data. |
| Years | January 1940–October 2026. 1,042 months in each series, no gaps. |
| Baseline | 1971–2000 mean of each calendar month. A full year is the mean of its twelve monthly anomalies. |
| Colour | ColorBrewer RdBu, spanning ±2.6 standard deviations of that series' 1940–2000 annual anomalies. |
| Warming figure | 2016–2025 mean minus 1940–1969 mean. The partial year is not included. |
| 2026 | Partial. The file ends at **October 2026**. Each 2026 stripe is the mean of the January–October anomalies. November was not in the file on the access date. |

**World.** OWID's `World` entity (code `OWID_WRL`) for this indicator is the
mean over land and ocean. The chart has no separate global-land series, so the
card is labelled World, not Global land. The monthly values used here run from
about 11.5 °C to 17.0 °C, which is a global land-and-ocean mean, not a
land-only one. OWID's own description says global averages are calculated over
all land and ocean surfaces, and country averages over land inside
administrative borders.

`python scripts/update_ghana_stripes.py` re-downloads the chart and rewrites
every `generator: era5-owid` SVG, `_data/warming_stripes.json`, and
`_data/era5_monthly.csv`. The same SVGs are the hero, the grid, the footer
rule, and the page backdrops.

## Licence

Site content © Kwesi A. Quagraine. The theme code descends from
[contrast](https://github.com/niklasbuschmann/contrast) (public domain) but has been
rewritten; see `UNLICENSE.txt`.
