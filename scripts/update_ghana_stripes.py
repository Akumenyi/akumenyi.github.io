#!/usr/bin/env python3
"""Rebuild the Ghana warming stripes from one ERA5 country-mean series.

Berkeley Earth's public per-country files stop at December 2020. Extending
them with a second dataset would mix products, so Ghana is drawn entirely
from ECMWF ERA5 monthly averaged 2 m temperature, as a latitude-weighted
country mean published by Our World in Data.

Nothing is invented. A missing month is a hard stop: the series ends at the
last month the file actually contains, and a year that does not reach
December is the mean of the months that are present, flagged as partial.

The palette and the baseline match the other stripes on the site. Each
month's anomaly is the country-mean temperature minus the 1971-2000 mean of
that calendar month. A complete year is the mean of its twelve monthly
anomalies. Colour is ColorBrewer RdBu across ±2.6 standard deviations of the
annual anomalies in 1901-2000. ERA5 starts in 1940, so that window is the
years the series actually has, 1940-2000.

Usage:
    python scripts/update_ghana_stripes.py
"""

from __future__ import annotations

import calendar
import csv
import io
import statistics
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import REPO_ROOT, load_json, log, now_iso, write_json_if_changed  # noqa: E402
from warming_stripes import build_stripes, render_svg  # noqa: E402

CSV_URL = (
    "https://ourworldindata.org/grapher/average-monthly-surface-temperature.csv"
    "?v=1&csvType=full&useColumnShortNames=true"
)
META_URL = (
    "https://ourworldindata.org/grapher/average-monthly-surface-temperature.metadata.json"
    "?v=1&csvType=full&useColumnShortNames=true"
)
CHART_URL = "https://ourworldindata.org/grapher/average-monthly-surface-temperature"
CDS_URL = (
    "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels-monthly-means"
)

OUTPUT_JSON = REPO_ROOT / "_data" / "warming_stripes.json"
MONTHLY_CSV = REPO_ROOT / "_data" / "ghana_era5_monthly.csv"
SVG_PATH = REPO_ROOT / "assets" / "img" / "stripes" / "ghana.svg"

ENTITY = "Ghana"
# ERA5 monthly means for Ghana sit in a narrow band. A value outside it means
# the file schema changed or a row was truncated, and the stripes must not update.
PLAUSIBLE_C = (15.0, 45.0)
BASELINE_START, BASELINE_END = 1971, 2000

MONTHS = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)


def month_end(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def fetch_text(session, url: str) -> str:
    response = session.get(url, timeout=180)
    response.raise_for_status()
    return response.text


def parse_ghana(csv_text: str) -> list[tuple[int, int, float]]:
    """Monthly country means for Ghana, oldest first. Raises if the file is unusable."""
    rows = []
    reader = csv.DictReader(io.StringIO(csv_text))
    fields = set(reader.fieldnames or [])
    if "entity" not in fields or "month" not in fields or "temperature_2m" not in fields:
        raise SystemExit(f"unexpected CSV columns: {reader.fieldnames}")
    for row in reader:
        if row.get("entity") != ENTITY:
            continue
        try:
            year_s, month_s = row["month"].split("-")
            year, month = int(year_s), int(month_s)
            value = float(row["temperature_2m"])
        except (TypeError, ValueError) as exc:
            raise SystemExit(f"unreadable Ghana row {row!r}: {exc}") from exc
        if not 1 <= month <= 12 or value != value:
            raise SystemExit(f"rejected Ghana row {row!r}")
        if not PLAUSIBLE_C[0] <= value <= PLAUSIBLE_C[1]:
            raise SystemExit(f"Ghana temperature {value} °C in {year}-{month:02d} is outside {PLAUSIBLE_C}")
        rows.append((year, month, value))
    if not rows:
        raise SystemExit("the CSV contained no Ghana rows")
    rows.sort()
    seen = set()
    for year, month, _value in rows:
        if (year, month) in seen:
            raise SystemExit(f"duplicate month {year}-{month:02d}")
        seen.add((year, month))
    # No gaps, and no month that has not finished yet. A hole or a future
    # month would mean the file is not the continuous observed series.
    today = date.today()
    expect_y, expect_m = rows[0][0], rows[0][1]
    for year, month, _value in rows:
        if (year, month) != (expect_y, expect_m):
            raise SystemExit(
                f"gap in the Ghana series: expected {expect_y}-{expect_m:02d}, "
                f"found {year}-{month:02d}. Not filling it."
            )
        if month_end(year, month) > today:
            raise SystemExit(f"{year}-{month:02d} has not ended yet ({today.isoformat()}); refusing it")
        expect_m += 1
        if expect_m == 13:
            expect_y, expect_m = expect_y + 1, 1
    return rows


def monthly_anomalies(rows: list[tuple[int, int, float]]) -> dict[tuple[int, int], float]:
    """Anomaly versus the 1971-2000 mean of the same calendar month."""
    by_month: dict[int, list[float]] = {m: [] for m in range(1, 13)}
    values = {(y, m): t for y, m, t in rows}
    for month in range(1, 13):
        for year in range(BASELINE_START, BASELINE_END + 1):
            if (year, month) not in values:
                raise SystemExit(f"baseline is missing {year}-{month:02d}")
            by_month[month].append(values[(year, month)])
    clim = {m: statistics.fmean(samples) for m, samples in by_month.items()}
    return {key: temp - clim[key[1]] for key, temp in values.items()}


def annual_series(anomalies: dict[tuple[int, int], float]) -> tuple[dict[int, float], int | None, int]:
    """Complete years, plus a trailing partial year if it runs from January with no gaps.

    Returns (year -> anomaly, partial year or None, last month number).
    """
    by_year: dict[int, list[int]] = {}
    for year, month in anomalies:
        by_year.setdefault(year, []).append(month)
    last_year = max(by_year)
    partial: int | None = None
    annual: dict[int, float] = {}
    last_month = max(by_year[last_year])
    for year, months in by_year.items():
        months_sorted = sorted(months)
        if months_sorted != list(range(1, len(months_sorted) + 1)):
            raise SystemExit(f"{year} is not a contiguous run from January: {months_sorted}")
        if len(months_sorted) == 12:
            annual[year] = statistics.fmean(anomalies[(year, m)] for m in months_sorted)
            continue
        if year != last_year:
            raise SystemExit(f"{year} is an incomplete year in the middle of the series")
        partial = year
        annual[year] = statistics.fmean(anomalies[(year, m)] for m in months_sorted)
    return annual, partial, last_month


def metadata_note(meta: dict) -> dict:
    column = (meta.get("columns") or {}).get("temperature_2m") or {}
    updated = column.get("lastUpdated") or ""
    citation = column.get("citationLong") or column.get("citationShort") or ""
    if not updated or not citation:
        raise SystemExit("OWID metadata did not include lastUpdated and a citation")
    return {"dataset_updated": updated, "citation": citation}


def write_monthly_csv(rows, anomalies) -> None:
    MONTHLY_CSV.parent.mkdir(parents=True, exist_ok=True)
    with MONTHLY_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["year", "month", "temperature_c", "anomaly_c"])
        for year, month, temp in rows:
            writer.writerow([year, f"{month:02d}", f"{temp:.6f}", f"{anomalies[(year, month)]:.6f}"])


def main() -> int:
    try:
        import requests
    except ImportError:
        log("requests is not installed; run `pip install -r scripts/requirements.txt`")
        return 2

    session = requests.Session()
    session.headers["User-Agent"] = "akumenyi.github.io warming-stripes sync"

    try:
        csv_text = fetch_text(session, CSV_URL)
        meta = metadata_note(session.get(META_URL, timeout=60).json())
    except Exception as exc:  # noqa: BLE001
        log(f"Ghana: fetch failed ({type(exc).__name__}: {exc}). Leaving the existing stripes.")
        return 0

    rows = parse_ghana(csv_text)
    anomalies = monthly_anomalies(rows)
    annual, partial_year, last_month = annual_series(anomalies)
    built = build_stripes(annual, start_year=min(annual))

    first_year, last_year = built["first_year"], built["last_year"]
    month_name = MONTHS[last_month - 1]
    if partial_year:
        partial_label = f"Jan–{month_name}"
        span_label = f"{first_year}–{month_name} {last_year}"
        svg_label = (
            f"Warming stripes for Ghana, {first_year} to {month_name} {last_year}. "
            f"{last_year} is the mean of {partial_label} anomalies only."
        )
    else:
        partial_label = ""
        span_label = f"{first_year}–{last_year}"
        svg_label = f"Warming stripes for Ghana, {first_year} to {last_year}"

    # The warming figure on the card compares complete years only, so a
    # partial final year does not pull the latest decade.
    complete = [s for s in built["stripes"] if s["year"] != partial_year]
    if len(complete) < 40:
        raise SystemExit(f"only {len(complete)} complete years; refusing to draw")
    warming = round(
        statistics.fmean(s["anomaly"] for s in complete[-10:])
        - statistics.fmean(s["anomaly"] for s in complete[:30]),
        2,
    )
    partial_anomaly = next(s["anomaly"] for s in built["stripes"] if s["year"] == partial_year) if partial_year else None

    SVG_PATH.parent.mkdir(parents=True, exist_ok=True)
    SVG_PATH.write_text(render_svg("Ghana", built, label=svg_label), encoding="utf-8")
    write_monthly_csv(rows, anomalies)

    previous = load_json(OUTPUT_JSON, {}) or {}
    countries = list(previous.get("countries") or [])
    record = {
        "slug": "ghana",
        "name": "Ghana",
        "region": "West Africa",
        "reported_name": "Ghana",
        "local": True,
        "feature": True,
        "first_year": first_year,
        "last_year": last_year,
        "last_month": f"{last_year}-{last_month:02d}",
        "partial_year": partial_year,
        "partial_label": partial_label,
        "span_label": span_label,
        "years": len(built["stripes"]),
        "baseline": "1971-2000",
        "scale_window": f"{first_year}-2000",
        "scale": built["scale"],
        "warming": warming,
        "anomaly_partial_c": partial_anomaly,
        "source": "ERA5 via Our World in Data",
        "source_url": CHART_URL,
        "dataset_url": CDS_URL,
        "dataset_updated": meta["dataset_updated"],
        "accessed": date.today().isoformat(),
        "citation": meta["citation"],
        "svg": "/assets/img/stripes/ghana.svg",
    }
    replaced = False
    for index, country in enumerate(countries):
        if country.get("slug") == "ghana":
            countries[index] = record
            replaced = True
            break
    if not replaced:
        countries.append(record)

    payload = dict(previous)
    payload["generated_at"] = now_iso()
    payload["countries"] = countries
    write_json_if_changed(OUTPUT_JSON, payload)

    log(
        f"Ghana: {span_label}, {len(rows)} months, "
        f"partial anomaly {partial_anomaly} °C, warming {warming} °C, "
        f"OWID updated {meta['dataset_updated']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
