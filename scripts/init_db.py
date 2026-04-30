"""Initialize and populate the SQLite events database from CSV and config files.

Usage:
    python scripts/init_db.py          # Create/rebuild database
    python scripts/init_db.py --info   # Print database summary

Creates db/sa_events.db with tables:
  - events           (event registry from config/events.json)
  - track_points     (storm track waypoints per event)
  - severity         (municipality/province severity ratings per event)
  - sdr_documents    (SDR manifest entries per event)
  - ida_records      (IDA needs-assessment records)
"""

import csv
import json
import os
import sqlite3
import sys
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DB_PATH = BASE_DIR / "db" / "sa_events.db"
EVENTS_JSON = BASE_DIR / "config" / "events.json"


def create_schema(conn):
    """Create all tables."""
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS events (
        slug            TEXT PRIMARY KEY,
        name            TEXT NOT NULL,
        type            TEXT NOT NULL,
        glide           TEXT UNIQUE NOT NULL,
        season          INTEGER,
        basin           TEXT,
        jtwc_designation TEXT,
        date_start      TEXT,
        date_end        TEXT,
        date_landfall   TEXT,
        peak_wind_kt    REAL,
        peak_wind_kmh   REAL,
        peak_category   TEXT,
        primary_territory TEXT,
        affected_territories TEXT,   -- JSON array
        reliefweb_id    TEXT,
        reliefweb_url   TEXT,
        gdacs_event_id  INTEGER,
        gdacs_episode_id INTEGER,
        gdacs_report_url TEXT
    );

    CREATE TABLE IF NOT EXISTS track_points (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        event_slug      TEXT NOT NULL REFERENCES events(slug),
        datetime        TEXT NOT NULL,
        lat             REAL NOT NULL,
        lon             REAL NOT NULL,
        wind_kt         REAL,
        wind_kmh        REAL,
        wind_mph        REAL,
        pressure_hpa    REAL,
        category        TEXT,
        ss_category_num INTEGER,
        is_peak         INTEGER DEFAULT 0,
        is_landfall     INTEGER DEFAULT 0,
        remarks         TEXT,
        UNIQUE(event_slug, datetime)
    );

    CREATE TABLE IF NOT EXISTS severity (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        event_slug      TEXT NOT NULL REFERENCES events(slug),
        sub_analysis    TEXT,            -- e.g. 'chuuk'
        adm0_name       TEXT,
        adm0_pcode      TEXT,
        adm1_name       TEXT,
        adm1_pcode      TEXT,
        adm2_name       TEXT,
        adm2_pcode      TEXT,
        region          TEXT,
        sub_group       TEXT,
        main_outer      TEXT,
        population_2010 INTEGER,
        population_2024_est INTEGER,
        severity_phase  INTEGER,
        severity_label  TEXT,
        date_assigned   TEXT,
        source          TEXT,
        justification   TEXT,
        UNIQUE(event_slug, adm2_pcode)
    );

    CREATE TABLE IF NOT EXISTS sdr_documents (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        event_slug      TEXT NOT NULL REFERENCES events(slug),
        rw_report_id    INTEGER,
        title           TEXT,
        date_published  TEXT,
        format          TEXT,
        sources         TEXT,
        territory       TEXT,
        file_path       TEXT,
        file_status     TEXT,
        UNIQUE(event_slug, rw_report_id, file_path)
    );

    CREATE TABLE IF NOT EXISTS ida_records (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        event_slug      TEXT NOT NULL REFERENCES events(slug),
        submission_date TEXT,
        state           TEXT,
        municipality    TEXT,
        village         TEXT,
        adm2_pcode      TEXT,
        event_type      TEXT,
        housing_damage  TEXT,
        wash_damage     TEXT,
        health_impact   TEXT,
        displacement    TEXT,
        raw_json        TEXT            -- Full row as JSON for reference
    );

    CREATE INDEX IF NOT EXISTS idx_track_event ON track_points(event_slug);
    CREATE INDEX IF NOT EXISTS idx_severity_event ON severity(event_slug);
    CREATE INDEX IF NOT EXISTS idx_sdr_event ON sdr_documents(event_slug);
    CREATE INDEX IF NOT EXISTS idx_ida_event ON ida_records(event_slug);
    """)
    conn.commit()


def load_events(conn):
    """Load events from config/events.json into events table."""
    with open(EVENTS_JSON, encoding="utf-8") as f:
        cfg = json.load(f)

    for slug, ev in cfg["events"].items():
        rw = ev.get("reliefweb", {})
        gd = ev.get("gdacs", {})
        conn.execute("""
            INSERT OR REPLACE INTO events
            (slug, name, type, glide, season, basin, jtwc_designation,
             date_start, date_end, date_landfall,
             peak_wind_kt, peak_wind_kmh, peak_category,
             primary_territory, affected_territories,
             reliefweb_id, reliefweb_url,
             gdacs_event_id, gdacs_episode_id, gdacs_report_url)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            slug, ev["name"], ev["type"], ev["glide"],
            ev.get("season"), ev.get("basin"), ev.get("jtwc_designation"),
            ev.get("date_start"), ev.get("date_end"), ev.get("date_landfall"),
            ev.get("peak_wind_kt"), ev.get("peak_wind_kmh"), ev.get("peak_category"),
            ev.get("primary_territory"),
            json.dumps(ev.get("affected_territories", [])),
            rw.get("disaster_id"), rw.get("disaster_url"),
            gd.get("event_id"), gd.get("episode_id"), gd.get("report_url"),
        ))
    conn.commit()
    print(f"  Events: {len(cfg['events'])} loaded")


def load_track_csv(conn, event_slug, csv_path):
    """Load storm track waypoints from CSV."""
    if not csv_path.exists():
        print(f"  Track CSV not found: {csv_path}")
        return
    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    conn.execute("DELETE FROM track_points WHERE event_slug = ?", (event_slug,))
    for row in rows:
        conn.execute("""
            INSERT INTO track_points
            (event_slug, datetime, lat, lon, wind_kt, wind_kmh, wind_mph,
             pressure_hpa, category, ss_category_num, is_peak, is_landfall, remarks)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            event_slug, row.get("datetime"),
            float(row.get("lat", 0)), float(row.get("lon", 0)),
            float(row["wind_kt"]) if row.get("wind_kt") else None,
            float(row["wind_kmh"]) if row.get("wind_kmh") else None,
            float(row["wind_mph"]) if row.get("wind_mph") else None,
            float(row["pressure_hpa"]) if row.get("pressure_hpa") else None,
            row.get("category"),
            int(row["ss_category_num"]) if row.get("ss_category_num") else None,
            1 if row.get("is_peak", "").lower() == "true" else 0,
            1 if row.get("is_landfall", "").lower() == "true" else 0,
            row.get("remarks", ""),
        ))
    conn.commit()
    print(f"  Track: {len(rows)} waypoints from {csv_path.name}")


def load_severity_csv(conn, event_slug, csv_path, sub_analysis="chuuk"):
    """Load severity ratings from CSV."""
    if not csv_path.exists():
        print(f"  Severity CSV not found: {csv_path}")
        return
    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    conn.execute("DELETE FROM severity WHERE event_slug = ?", (event_slug,))
    for row in rows:
        conn.execute("""
            INSERT INTO severity
            (event_slug, sub_analysis, adm0_name, adm0_pcode,
             adm1_name, adm1_pcode, adm2_name, adm2_pcode,
             region, sub_group, main_outer,
             population_2010, population_2024_est,
             severity_phase, severity_label, date_assigned, source, justification)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            event_slug, sub_analysis,
            row.get("adm0_name"), row.get("adm0_pcode"),
            row.get("adm1_name"), row.get("adm1_pcode"),
            row.get("adm2_name"), row.get("adm2_pcode"),
            row.get("region"), row.get("sub_group"), row.get("main_outer"),
            int(row["population_2010"]) if row.get("population_2010") else None,
            int(row["population_2024_est"]) if row.get("population_2024_est") else None,
            int(row["severity_phase"]) if row.get("severity_phase") else None,
            row.get("severity_label"),
            row.get("date_assigned"),
            row.get("source"),
            row.get("justification"),
        ))
    conn.commit()
    print(f"  Severity: {len(rows)} municipalities from {csv_path.name}")


def load_sdr_manifest(conn, event_slug, manifest_path):
    """Load SDR manifest.json into sdr_documents table."""
    if not manifest_path.exists():
        print(f"  SDR manifest not found: {manifest_path}")
        return
    with open(manifest_path, encoding="utf-8") as f:
        manifest = json.load(f)

    conn.execute("DELETE FROM sdr_documents WHERE event_slug = ?", (event_slug,))
    count = 0
    for report in manifest.get("reports", []):
        files = report.get("files", [])
        if not files:
            # Report with no attachments — store as metadata-only entry
            conn.execute("""
                INSERT OR IGNORE INTO sdr_documents
                (event_slug, rw_report_id, title, date_published, format, sources, territory, file_path, file_status)
                VALUES (?,?,?,?,?,?,?,?,?)
            """, (
                event_slug, report.get("id"), report.get("title"),
                report.get("date"), report.get("format"), report.get("sources"),
                report.get("territory"), None, "no_attachment",
            ))
            count += 1
        else:
            for fobj in files:
                conn.execute("""
                    INSERT OR IGNORE INTO sdr_documents
                    (event_slug, rw_report_id, title, date_published, format, sources, territory, file_path, file_status)
                    VALUES (?,?,?,?,?,?,?,?,?)
                """, (
                    event_slug, report.get("id"), report.get("title"),
                    report.get("date"), report.get("format"), report.get("sources"),
                    report.get("territory"), fobj.get("path"), fobj.get("status"),
                ))
                count += 1
    conn.commit()
    print(f"  SDR: {count} document entries from manifest")


def print_info(conn):
    """Print database summary."""
    print("\n" + "="*60)
    print("A-A-Tools Database Summary")
    print("="*60)

    for table in ["events", "track_points", "severity", "sdr_documents", "ida_records"]:
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table}: {count} rows")

    print("\nEvents:")
    for row in conn.execute("SELECT slug, name, glide, date_start, peak_category FROM events"):
        print(f"  {row[0]:20s} {row[1]:30s} {row[2]:25s} {row[3] or '':12s} {row[4] or ''}")

    print("\nTrack points per event:")
    for row in conn.execute("""
        SELECT event_slug, COUNT(*), MIN(datetime), MAX(datetime)
        FROM track_points GROUP BY event_slug
    """):
        print(f"  {row[0]:20s} {row[1]:3d} points  {row[2]} → {row[3]}")

    print("\nSeverity per event:")
    for row in conn.execute("""
        SELECT event_slug, sub_analysis, COUNT(*),
               SUM(CASE WHEN severity_phase = 5 THEN 1 ELSE 0 END) as p5,
               SUM(CASE WHEN severity_phase = 4 THEN 1 ELSE 0 END) as p4,
               SUM(CASE WHEN severity_phase = 3 THEN 1 ELSE 0 END) as p3
        FROM severity GROUP BY event_slug, sub_analysis
    """):
        print(f"  {row[0]:20s} ({row[1]:6s}) {row[2]:3d} areas  "
              f"P5={row[3]} P4={row[4]} P3={row[5]}")


def main():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")

    if "--info" in sys.argv:
        print_info(conn)
        conn.close()
        return

    print(f"Database: {DB_PATH}")
    create_schema(conn)

    # Load events from config
    print("\nLoading events...")
    load_events(conn)

    # Load Sinlaku track
    print("\nLoading sinlaku-fsm data...")
    # Try new path first, fall back to old path
    track_csv = BASE_DIR / "data" / "events" / "sinlaku-fsm" / "track" / "sinlaku_track.csv"
    if not track_csv.exists():
        track_csv = BASE_DIR / "data" / "severity" / "sinlaku_track.csv"
    load_track_csv(conn, "sinlaku-fsm", track_csv)

    # Load Chuuk severity
    sev_csv = BASE_DIR / "data" / "events" / "sinlaku-fsm" / "severity" / "chuuk_severity.csv"
    if not sev_csv.exists():
        sev_csv = BASE_DIR / "data" / "severity" / "chuuk_severity.csv"
    load_severity_csv(conn, "sinlaku-fsm", sev_csv, sub_analysis="chuuk")

    # Load SDR manifests
    for slug in ["sinlaku-fsm", "maila-slb"]:
        manifest = BASE_DIR / "data" / "sdr" / slug / "manifest.json"
        if manifest.exists():
            print(f"\nLoading SDR manifest for {slug}...")
            load_sdr_manifest(conn, slug, manifest)

    print_info(conn)
    conn.close()
    print(f"\nDone: {DB_PATH}")


if __name__ == "__main__":
    main()
