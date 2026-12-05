#!/usr/bin/env python3
"""Rebuild every warming-stripe series from one ERA5 product.

The series are the `generator: era5-owid` entries in `_data/cvf_members.yml`.
Each month is ECMWF ERA5 monthly averaged 2 m temperature, as published by
Our World in Data (variable `temperature_2m`): a latitude-weighted mean.
Countries are land inside the national border. OWID's World entity is the
mean over land and ocean; this chart has no separate global-land series, so
that card is labelled World rather than Global land.

Nothing is invented. A series is used only when it has every month from
January 1940 through the latest finished month that the file actually
contains, with no gaps and no duplicates. A year that does not reach
December is the mean of the months that are present and is marked partial.
A series that fails those checks is left on its previous file and named in
`failures`.

Anomalies are the monthly temperature minus the 1971-2000 mean of that
calendar month. A complete year is the mean of its twelve monthly anomalies.
Colour is ColorBrewer RdBu across ±2.6 standard deviations of that series'
1940-2000 annual anomalies. The warming figure is the 2016-2025 mean minus
the 1940-1969 mean, so a partial final year is not in it.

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

import yaml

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
SOURCE = "ERA5 via Our World in Data"

MEMBERS_PATH = REPO_ROOT / "_data" / "cvf_members.yml"
OUTPUT_JSON = REPO_ROOT / "_data" / "warming_stripes.json"
MONTHLY_CSV = REPO_ROOT / "_data" / "era5_monthly.csv"
SVG_DIR = REPO_ROOT / "assets" / "img" / "stripes"

# Wide enough for a global mean (~12 °C) and a hot tropical month, narrow
# enough to reject a Kelvin value or a truncated field.
PLAUSIBLE_C = (-60.0, 55.0)
BASELINE_START, BASELINE_END = 1971, 2000
REQUIRED_START = (1940, 1)
EARLY_YEARS = range(1940, 1970)
LATE_YEARS = range(2016, 2026)

MONTHS = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)


def month_end(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def next_month(year: int, month: int) -> tuple[int, int]:
    return (year + 1, 1) if month == 12 else (year, month + 1)


def fetch_text(session, url: str) -> str:
    response = session.get(url, timeout=180)
    response.raise_for_status()
    return response.text


def load_rows(csv_text: str) -> dict[str, list[tuple[int, int, float]]]:
    reader = csv.DictReader(io.StringIO(csv_text))
    fields = set(reader.fieldnames or [])
    if "entity" not in fields or "month" not in fields or "temperature_2m" not in fields:
        raise SystemExit(f"unexpected CSV columns: {reader.fieldnames}")
    grouped: dict[str, list[tuple[int, int, float]]] = {}
    for row in reader:
        entity = row.get("entity") or ""
        try:
            year_s, month_s = row["month"].split("-")
            year, month = int(year_s), int(month_s)
            value = float(row["temperature_2m"])
        except (TypeError, ValueError):
            continue
        if not 1 <= month <= 12 or value != value:
            continue
        grouped.setdefault(entity, []).append((year, month, value))
    for rows in grouped.values():
        rows.sort()
    return grouped


def contiguous_through(rows: list[tuple[int, int, float]], end: tuple[int, int]) -> str | None:
    """Return an error string, or None when `rows` is exactly 1940-01..end."""
    if not rows:
        return "no rows"
    today = date.today()
    seen: set[tuple[int, int]] = set()
    expect = REQUIRED_START
    for year, month, value in rows:
        if (year, month) < REQUIRED_START:
            continue
        if (year, month) in seen:
            return f"duplicate {year}-{month:02d}"
        if not PLAUSIBLE_C[0] <= value <= PLAUSIBLE_C[1]:
            return f"{value} °C in {year}-{month:02d} is outside {PLAUSIBLE_C}"
        if month_end(year, month) > today:
            return f"{year}-{month:02d} has not ended ({today.isoformat()})"
        if (year, month) != expect:
            return f"gap: expected {expect[0]}-{expect[1]:02d}, found {year}-{month:02d}"
        seen.add((year, month))
        expect = next_month(year, month)
        if (year, month) == end:
            return None
    return f"ends at {rows[-1][0]}-{rows[-1][1]:02d}, short of {end[0]}-{end[1]:02d}"


def latest_finished_month(rows: list[tuple[int, int, float]]) -> tuple[int, int] | None:
    """Last month of a contiguous run from January 1940 that has already ended."""
    today = date.today()
    expect = REQUIRED_START
    last = None
    seen: set[tuple[int, int]] = set()
    for year, month, value in rows:
        if (year, month) < REQUIRED_START:
            continue
        if (year, month) in seen or (year, month) != expect:
            break
        if not PLAUSIBLE_C[0] <= value <= PLAUSIBLE_C[1]:
            break
        if month_end(year, month) > today:
            break
        seen.add((year, month))
        last = (year, month)
        expect = next_month(year, month)
    return last


def monthly_anomalies(rows: list[tuple[int, int, float]], end: tuple[int, int]) -> dict[tuple[int, int], float]:
    values = {(y, m): t for y, m, t in rows if REQUIRED_START <= (y, m) <= end}
    clim = {}
    for month in range(1, 13):
        samples = [values[(year, month)] for year in range(BASELINE_START, BASELINE_END + 1)]
        if len(samples) != 30:
            raise SystemExit(f"baseline month {month} has {len(samples)} years")
        clim[month] = statistics.fmean(samples)
    return {key: temp - clim[key[1]] for key, temp in values.items()}


def annual_series(anomalies: dict[tuple[int, int], float]) -> tuple[dict[int, float], int | None, int]:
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
        mean = statistics.fmean(anomalies[(year, m)] for m in months_sorted)
        if len(months_sorted) == 12:
            annual[year] = mean
            continue
        if year != last_year:
            raise SystemExit(f"{year} is an incomplete year in the middle of the series")
        partial = year
        annual[year] = mean
    return annual, partial, last_month


def warming_figure(stripes: list[dict], partial_year: int | None) -> float:
    by_year = {s["year"]: s["anomaly"] for s in stripes if s["year"] != partial_year}
    early = [by_year[year] for year in EARLY_YEARS if year in by_year]
    late = [by_year[year] for year in LATE_YEARS if year in by_year]
    if len(early) != 30 or len(late) != 10:
        raise SystemExit(f"warming window is short: {len(early)} early years, {len(late)} late years")
    return round(statistics.fmean(late) - statistics.fmean(early), 2)


def labels(name: str, first_year: int, last_year: int, last_month: int, partial_year: int | None) -> tuple[str, str, str]:
    month_name = MONTHS[last_month - 1]
    if partial_year:
        partial_label = f"Jan–{month_name}"
        span_label = f"{first_year}–{month_name} {last_year}"
        svg_label = (
            f"Warming stripes for {name}, {first_year} to {month_name} {last_year}. "
            f"{last_year} is the mean of {partial_label} anomalies only."
        )
    else:
        partial_label = ""
        span_label = f"{first_year}–{last_year}"
        svg_label = f"Warming stripes for {name}, {first_year} to {last_year}"
    return partial_label, span_label, svg_label


def metadata_note(meta: dict) -> dict:
    column = (meta.get("columns") or {}).get("temperature_2m") or {}
    updated = column.get("lastUpdated") or ""
    citation = column.get("citationLong") or column.get("citationShort") or ""
    description = column.get("descriptionProcessing") or ""
    if not updated or not citation:
        raise SystemExit("OWID metadata did not include lastUpdated and a citation")
    return {"dataset_updated": updated, "citation": citation, "processing": description}


def write_monthly_csv(tables: list[tuple[str, list[tuple[int, int, float]], dict]]) -> None:
    MONTHLY_CSV.parent.mkdir(parents=True, exist_ok=True)
    with MONTHLY_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["slug", "year", "month", "temperature_c", "anomaly_c"])
        for slug, rows, anomalies in tables:
            for year, month, temp in rows:
                key = (year, month)
                if key not in anomalies:
                    continue
                writer.writerow([slug, year, f"{month:02d}", f"{temp:.6f}", f"{anomalies[key]:.6f}"])


def main() -> int:
    try:
        import requests
    except ImportError:
        log("requests is not installed; run `pip install -r scripts/requirements.txt`")
        return 2

    members = yaml.safe_load(MEMBERS_PATH.read_text(encoding="utf-8")) or []
    targets = [entry for entry in members if entry.get("generator") == "era5-owid"]
    if not targets:
        log("no era5-owid entries in _data/cvf_members.yml")
        return 0

    session = requests.Session()
    session.headers["User-Agent"] = "akumenyi.github.io warming-stripes sync"
    try:
        grouped = load_rows(fetch_text(session, CSV_URL))
        meta = metadata_note(session.get(META_URL, timeout=60).json())
    except Exception as exc:  # noqa: BLE001
        log(f"ERA5 fetch failed ({type(exc).__name__}: {exc}). Leaving the existing stripes.")
        return 0

    # The latest month is the furthest contiguous run from 1940-01 that any
    # requested entity actually has. Others must reach that same month.
    ends = []
    for entry in targets:
        rows = grouped.get(entry.get("owid") or entry["name"], [])
        end = latest_finished_month(rows)
        if end:
            ends.append(end)
    if not ends:
        log("no requested entity has a contiguous series from 1940-01. Leaving existing stripes.")
        return 0
    end = max(ends)
    log(f"latest finished month in the file: {end[0]}-{end[1]:02d}")

    previous = load_json(OUTPUT_JSON, {}) or {}
    previous_countries = {c["slug"]: c for c in previous.get("countries", [])}
    built: dict[str, dict] = {}
    tables = []
    failures: list[str] = []

    for entry in targets:
        slug = entry["slug"]
        entity = entry.get("owid") or entry["name"]
        rows = grouped.get(entity, [])
        problem = contiguous_through(rows, end)
        if problem:
            failures.append(f"{slug}: {problem}; left on the previous file")
            log(f"{slug}: NOT updated ({problem})")
            continue
        try:
            anomalies = monthly_anomalies(rows, end)
            annual, partial_year, last_month = annual_series(anomalies)
            drawn = build_stripes(annual, start_year=min(annual))
            warming = warming_figure(drawn["stripes"], partial_year)
        except SystemExit as exc:
            failures.append(f"{slug}: {exc}; left on the previous file")
            log(f"{slug}: NOT updated ({exc})")
            continue

        partial_label, span_label, svg_label = labels(
            entry["name"], drawn["first_year"], drawn["last_year"], last_month, partial_year
        )
        partial_anomaly = None
        if partial_year:
            partial_anomaly = next(s["anomaly"] for s in drawn["stripes"] if s["year"] == partial_year)
        SVG_DIR.mkdir(parents=True, exist_ok=True)
        (SVG_DIR / f"{slug}.svg").write_text(render_svg(entry["name"], drawn, label=svg_label), encoding="utf-8")
        kept = [(y, m, t) for y, m, t in rows if REQUIRED_START <= (y, m) <= end]
        tables.append((slug, kept, anomalies))
        old = previous_countries.get(slug, {}).get("warming")
        built[slug] = {
            "slug": slug,
            "name": entry["name"],
            "region": entry.get("region", ""),
            "reported_name": entity,
            "domain": entry.get("domain", ""),
            "local": True,
            "feature": bool(entry.get("feature")),
            "first_year": drawn["first_year"],
            "last_year": drawn["last_year"],
            "last_month": f"{drawn['last_year']}-{last_month:02d}",
            "partial_year": partial_year,
            "partial_label": partial_label,
            "span_label": span_label,
            "years": len(drawn["stripes"]),
            "baseline": "1971-2000",
            "scale_window": f"{drawn['first_year']}-2000",
            "scale": drawn["scale"],
            "warming": warming,
            "warming_window": "2016-2025 minus 1940-1969",
            "anomaly_partial_c": partial_anomaly,
            "source": SOURCE,
            "source_url": CHART_URL,
            "dataset_url": CDS_URL,
            "dataset_updated": meta["dataset_updated"],
            "accessed": date.today().isoformat(),
            "citation": meta["citation"],
            "svg": f"/assets/img/stripes/{slug}.svg",
        }
        log(f"{slug}: {span_label}, warming {old} -> {warming}, partial anomaly {partial_anomaly}")

    if not built:
        log("no series updated")
        return 0

    write_monthly_csv(tables)
    # The Ghana-only extract is replaced by the combined file.
    legacy = REPO_ROOT / "_data" / "ghana_era5_monthly.csv"
    if legacy.exists():
        legacy.unlink()

    countries = []
    for entry in members:
        slug = entry["slug"]
        if slug in built:
            countries.append(built[slug])
        elif slug in previous_countries:
            countries.append(previous_countries[slug])

    sample = next(iter(built.values()))
    shared_span = len({c["span_label"] for c in built.values()}) == 1
    payload = dict(previous)
    payload.update({
        "generated_at": now_iso(),
        "source": SOURCE,
        "source_url": CHART_URL,
        "dataset_url": CDS_URL,
        "dataset_updated": meta["dataset_updated"],
        "accessed": date.today().isoformat(),
        "citation": meta["citation"],
        "method": (
            "Monthly anomalies versus the 1971-2000 mean of each calendar month; "
            "a year is the mean of those anomalies. Colour spans ±2.6σ of each "
            "series' 1940-2000 annual anomalies. Warming is 2016-2025 minus 1940-1969."
        ),
        "span_label": sample["span_label"] if shared_span else "",
        "partial_year": sample["partial_year"] if shared_span else None,
        "partial_label": sample["partial_label"] if shared_span else "",
        "domain_note": (
            "World (OWID entity World, code OWID_WRL) is the mean over land and ocean. "
            "This indicator has no separate global-land series. "
            "Each country is the land mean inside its national border."
        ),
        "failures": failures,
        "countries": countries,
    })
    write_json_if_changed(OUTPUT_JSON, payload)
    log(f"done: {len(built)} updated, {len(failures)} left unchanged, OWID updated {meta['dataset_updated']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
