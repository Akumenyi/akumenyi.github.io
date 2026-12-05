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

- **Warming stripes** — real temperature records for CVF member states, rendered as
  page backdrops and a home-page grid. Ghana is an ERA5 country mean (see below);
  the other countries are Berkeley Earth. Refreshed on the same schedule.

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

## Ghana warming stripes

Ghana is not drawn from Berkeley Earth. That public country archive stops at
December 2020, and extending it with another dataset would mix products. Every
Ghana month comes from one series: **ECMWF ERA5** monthly averaged 2 m
temperature, as a latitude-weighted country mean (World Bank borders, land
only) published by Our World in Data.

| | |
|---|---|
| Dataset | ERA5 monthly averaged data on single levels from 1940 to present, 2 m temperature. Copernicus Climate Change Service. |
| Country mean | Our World in Data chart “Average monthly surface temperature”, variable `temperature_2m` (indicator 1357410). Latitude-weighted mean inside the national border. |
| Chart | https://ourworldindata.org/grapher/average-monthly-surface-temperature |
| CSV | https://ourworldindata.org/grapher/average-monthly-surface-temperature.csv?v=1&csvType=full&useColumnShortNames=true |
| Copernicus | https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-monthly-means |
| OWID updated | 2026-11-11 |
| Accessed | 2026-12-05 |
| Citation | Contains modified Copernicus Climate Change Service information (2026) — with major processing by Our World in Data. “Monthly average” [dataset]. Contains modified Copernicus Climate Change Service information, “ERA5 monthly averaged data on single levels from 1940 to present 2” [original data]. |
| Years | January 1940–October 2026. 1,042 months, no gaps. ERA5 begins in 1940, so the stripes start then rather than in 1901. |
| Baseline | 1971–2000 mean of each calendar month. A full year is the mean of its twelve monthly anomalies. |
| Colour | ColorBrewer RdBu, spanning ±2.6 standard deviations of the 1940–2000 annual anomalies (the site's 1901–2000 window, using every year the series actually has). |
| 2026 | Partial. The published country-mean file ends at **October 2026**. The 2026 stripe is the mean of the January–October anomalies: **+0.880 °C** versus 1971–2000. November 2026 was not in the file on the access date (ERA5 monthly means are released around the 6th of the next month; 30 November was also still missing from an ERA5 point check). No month was extrapolated or filled in. |

`python scripts/update_ghana_stripes.py` re-downloads the series and rewrites
`assets/img/stripes/ghana.svg`, the Ghana entry in `_data/warming_stripes.json`,
and `_data/ghana_era5_monthly.csv`. The same file is used on the homepage hero,
the stripes grid, and any page whose backdrop is Ghana.

## Licence

Site content © Kwesi A. Quagraine. The theme code descends from
[contrast](https://github.com/niklasbuschmann/contrast) (public domain) but has been
rewritten; see `UNLICENSE.txt`.
