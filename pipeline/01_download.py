"""
Download every raw dataset for the DS330 storms + migration project.

Run from the project folder:
    py pipeline\01_download.py        (Windows)
    python3 pipeline/01_download.py   (Mac/Linux)

Files land in data/raw/<source>/. Files already downloaded are skipped, so it
is safe to run again after an interruption. Uses only the Python standard
library -- nothing to install.

Sources
  noaa/    NOAA Storm Events "details" files, 1996-2025 (newest version of each year)
  irs/     IRS SOI county-to-county inflow + outflow CSVs, 2011-12 through 2023-24
  census/  Census county population estimates (1990s, 2000s, 2010s, 2020-2025)
  nws/     NWS forecast-zone to county correlation files (older ones via the Internet Archive)
  cpi/     CPI-U, all items, not seasonally adjusted (FRED series CPIAUCNS)
  boundaries/  us-atlas@3.0.1 county TopoJSON
"""

import csv
import hashlib
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------- settings --
STORM_FIRST_YEAR, STORM_LAST_YEAR = 1996, 2025
IRS_FIRST_YEAR, IRS_LAST_YEAR = 2011, 2023  # start year of each pair: 2011 -> "1112"

NOAA_DIR = "https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/"
IRS_DIR = "https://www.irs.gov/pub/irs-soi/"
CENSUS_DIR = "https://www2.census.gov/programs-surveys/popest/datasets/"
NWS_DIR = "https://www.weather.gov/source/gis/Shapefiles/County/"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCNS"

CENSUS_FILES = [
    "1990-2000/counties/asrh/co-99-10.txt",              # 1990-1999, by race/Hispanic origin (sum the 8 columns)
    "2000-2010/intercensal/county/co-est00int-tot.csv",  # 2000-2010 intercensal totals
    "2010-2020/counties/totals/co-est2020-alldata.csv",  # 2010-2020 (Vintage 2020)
    "2020-2025/counties/totals/co-est2025-alldata.csv",  # 2020-2025 (Vintage 2025)
]
NWS_FILES = ["bp18mr25.dbx", "bp16ap26.dbx"]  # in effect 18 Mar 2025 and 16 Apr 2026
# older zone files, no longer on weather.gov: (archive capture time, original url)
WAYBACK = "https://web.archive.org/web/{stamp}id_/{url}"
NWS_ARCHIVED = [
    ("20050912045115", "http://www.nws.noaa.gov/geodata/catalog/wsom/data/bp28de04.dbx"),
    ("20050912045108", "http://www.nws.noaa.gov/geodata/catalog/wsom/data/bp25my05.dbx"),
    ("20060710195556", "http://www.nws.noaa.gov:80/geodata/catalog/wsom/data/bp16mr06.dbx"),
    ("20070711114526", "http://www.nws.noaa.gov:80/geodata/catalog/wsom/data/bp31my07.dbx"),
    ("20080801144959", "http://www.nws.noaa.gov:80/geodata/catalog/wsom/data/bp01ap08.dbx"),
    ("20090330073316", "http://www.weather.gov:80/geodata/catalog/wsom/data/bp01ap09.dbx"),
    ("20100801005655", "http://www.weather.gov:80/geodata/catalog/wsom/data/bp01jn10.dbx"),
    ("20110603082959", "http://www.weather.gov/geodata/catalog/wsom/data/bp31my11.dbx"),
    ("20120620120635", "http://www.nws.noaa.gov:80/geodata/catalog/wsom/data/bp03ap12.dbx"),
    ("20130206214019", "http://www.nws.noaa.gov:80/geodata/catalog/wsom/data/bp04de12.dbx"),
    ("20141107115206", "http://www.nws.noaa.gov:80/geodata/catalog/wsom/data/bp07oc14.dbx"),
    ("20151024020427", "http://www.nws.noaa.gov:80/geodata/catalog/wsom/data/bp01oc15.dbx"),
    ("20160911145801", "http://www.nws.noaa.gov:80/geodata/catalog/wsom/data/bp16jn16.dbx"),
    ("20170508101340", "http://www.nws.noaa.gov/geodata/catalog/wsom/data/bp04ap17.dbx"),
    ("20201019062733", "https://www.weather.gov/source/gis/Shapefiles/County/bp03mr20.dbx"),
    ("20210322064256", "https://www.weather.gov/source/gis/Shapefiles/County/bp30mr21.dbx"),
    ("20220805173608", "https://www.weather.gov/source/gis/Shapefiles/County/bp22mr22.dbx"),
    ("20250524150544", "https://www.weather.gov/source/gis/Shapefiles/County/bp08mr23.dbx"),
    ("20240928223402", "https://www.weather.gov/source/gis/Shapefiles/County/bp05mr24.dbx"),
]
US_ATLAS_DIR = "https://cdn.jsdelivr.net/npm/us-atlas@3.0.1/"
US_ATLAS_FILES = ["counties-10m.json", "counties-albers-10m.json"]

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) DS330-class-project-downloader"}
# ---------------------------------------------------------------------------

STORM_RE = re.compile(r"StormEvents_details-ftp_v1\.0_d(\d{4})_c(\d{8})\.csv\.gz")


def fetch(url, tries=3):
    """Return the body of url, retrying a few times on network errors."""
    for attempt in range(1, tries + 1):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404, 410) or attempt == tries:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == tries:
                raise
        time.sleep(3 * attempt)


def latest_storm_files(listing_html, first, last):
    """Pick the newest version (highest c-date) of each year's details file."""
    best = {}
    for m in STORM_RE.finditer(listing_html):
        year, created = int(m.group(1)), m.group(2)
        if first <= year <= last and (year not in best or created > best[year][0]):
            best[year] = (created, m.group(0))
    return [best[y][1] for y in sorted(best)]


def plan():
    """Build the list of (folder, filename, url) to download."""
    jobs = []

    print("Reading the NOAA file listing...")
    listing = fetch(NOAA_DIR).decode("utf-8", "replace")
    storm = latest_storm_files(listing, STORM_FIRST_YEAR, STORM_LAST_YEAR)
    missing = sorted(set(range(STORM_FIRST_YEAR, STORM_LAST_YEAR + 1))
                     - {int(STORM_RE.match(f).group(1)) for f in storm})
    if missing:
        print(f"  WARNING: no storm file listed for {missing}")
    jobs += [("noaa", f, NOAA_DIR + f) for f in storm]
    jobs.append(("noaa", "Storm-Data-Bulk-csv-Format.pdf", NOAA_DIR + "Storm-Data-Bulk-csv-Format.pdf"))

    for y in range(IRS_FIRST_YEAR, IRS_LAST_YEAR + 1):
        pair = f"{y % 100:02d}{(y + 1) % 100:02d}"
        for kind in ("inflow", "outflow"):
            name = f"county{kind}{pair}.csv"
            jobs.append(("irs", name, IRS_DIR + name))
    for y in sorted({IRS_FIRST_YEAR, IRS_LAST_YEAR - 1, IRS_LAST_YEAR}):
        name = f"{y % 100:02d}{(y + 1) % 100:02d}inpublicmigdoc.pdf"
        jobs.append(("irs", name, IRS_DIR + name))

    jobs += [("census", p.rsplit("/", 1)[1], CENSUS_DIR + p) for p in CENSUS_FILES]
    jobs += [("nws", f, NWS_DIR + f) for f in NWS_FILES]
    jobs += [("nws", url.rsplit("/", 1)[1], WAYBACK.format(stamp=stamp, url=url)) for stamp, url in NWS_ARCHIVED]
    jobs.append(("cpi", "CPIAUCNS.csv", FRED_CSV))
    jobs += [("boundaries", f, US_ATLAS_DIR + f) for f in US_ATLAS_FILES]
    return jobs


def manifest_row(folder, name, url, data, when):
    return {
        "folder": folder, "file": name, "url": url, "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "downloaded_utc": when.strftime("%Y-%m-%d %H:%M"),
    }


def main():
    print(f"Saving to {RAW}\n")
    try:
        jobs = plan()
    except Exception as e:
        sys.exit(f"Could not read the NOAA listing ({e}). Check your internet connection and try again.")

    manifest_path = RAW / "MANIFEST.csv"
    manifest = {}
    if manifest_path.exists():
        with open(manifest_path, newline="") as fh:
            manifest = {(r["folder"], r["file"]): r for r in csv.DictReader(fh)}

    failed, got, skipped = [], 0, 0
    for i, (folder, name, url) in enumerate(jobs, 1):
        dest = RAW / folder / name
        tag = f"[{i:>2}/{len(jobs)}] {folder}/{name}"
        if dest.exists() and dest.stat().st_size > 0:
            print(f"{tag}  already here, skipped")
            skipped += 1
            if (folder, name) not in manifest:
                saved = datetime.fromtimestamp(dest.stat().st_mtime, timezone.utc)
                manifest[(folder, name)] = manifest_row(folder, name, url, dest.read_bytes(), saved)
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            data = fetch(url)
        except Exception as e:
            print(f"{tag}  FAILED ({e})")
            failed.append((folder, name, url, str(e)))
            continue
        part = dest.with_name(dest.name + ".part")
        part.write_bytes(data)
        part.replace(dest)
        got += 1
        print(f"{tag}  {len(data) / 1e6:6.1f} MB")
        manifest[(folder, name)] = manifest_row(folder, name, url, data, datetime.now(timezone.utc))

    RAW.mkdir(parents=True, exist_ok=True)
    with open(manifest_path, "w", newline="") as fh:
        w = csv.DictWriter(fh, ["folder", "file", "url", "bytes", "sha256", "downloaded_utc"])
        w.writeheader()
        w.writerows(manifest[k] for k in sorted(manifest))

    print("\nSummary")
    for folder in ("noaa", "irs", "census", "nws", "cpi", "boundaries"):
        files = [p for p in (RAW / folder).glob("*") if not p.name.endswith(".part")] if (RAW / folder).exists() else []
        mb = sum(p.stat().st_size for p in files) / 1e6
        print(f"  {folder:<7}{len(files):>3} files  {mb:8.1f} MB")
    print(f"  downloaded {got}, skipped {skipped}, failed {len(failed)}")
    if failed:
        print("\nThese failed. Run the script again, or open the link in a browser and save the")
        print("file into the folder shown:")
        for folder, name, url, err in failed:
            print(f"  data/raw/{folder}/  <-  {url}")
        sys.exit(1)


if __name__ == "__main__":
    main()
