# Environment Variables & Credentials

> Share this file with team members. Copy values into `.env` at the project root.
> The `.env` file is git-ignored and never committed.

---

## ReliefWeb API (V2)

| Variable | Value | Notes |
|----------|-------|-------|
| `RELIEFWEB_API_BASE_URL` | `https://api.reliefweb.int/v2` | V1 deprecated Nov 2025 |
| `RELIEFWEB_API_APPNAME` | `OCHA-HumanitarianAnalysis-M4P8Z1BqpeqpXGR8J` | Registered app identifier |

Docs: https://apidoc.reliefweb.int/

---

## GDACS API

| Variable | Value | Notes |
|----------|-------|-------|
| `GDACS_API_BASE_URL` | `https://www.gdacs.org/gdacsapi/api/1.0` | |
| `GDACS_CONTENT_URL` | `https://www.gdacs.org/contentdata/resources` | |
| `GDACS_SINLAKU_EVENT_ID` | `1001270` | Typhoon Sinlaku 2026 |
| `GDACS_SINLAKU_EPISODE_ID` | `16` | |

Docs: https://www.gdacs.org/gdacsapi/swagger/index.html

---

## KoboToolbox — Solomon Islands (NDMO)

Used by: `scripts/download_kobo.py`, `scripts/analyze_ida_maila.py`

| Variable | Value | Notes |
|----------|-------|-------|
| `KOBO_SERVER_URL` | `https://eu.kobotoolbox.org` | EU server |
| `KOBO_USERNAME` | `slb_ndmo` | |
| `KOBO_PASSWORD` | `slb@ndmo_1969` | |
| `KOBO_API_TOKEN` | `2206e634300b32e0f900d2f5763a469fefb32493` | Auto-retrieved if blank |
| `KOBO_ASSET_UID` | `adxAV2kWRBU2xP3iSjkCuD` | TC Maila IDA form |

---

## KoboToolbox — FSM / Chuuk (IMS)

Used by: `scripts/download_kobo_fsm.py`, `scripts/analyze_ida.py`

| Variable | Value | Notes |
|----------|-------|-------|
| `KOBO_FSM_SERVER_URL` | `https://eu.kobotoolbox.org` | EU server |
| `KOBO_FSM_USERNAME` | `admin_ims_fsm` | |
| `KOBO_FSM_PASSWORD` | `Fsm@Kobo#ims$2o25TRs` | |
| `KOBO_FSM_API_TOKEN` | `6c63ae0691a48f392c561677b20c0fe6ab594993` | Auto-retrieved if blank |
| `KOBO_FSM_ASSET_UID` | `ai7omZbiai255nrYeDrf9b` | Sinlaku IDA form |

---

## Pipeline Tracking Variables (auto-populated)

These are written automatically by the download scripts. Do not edit manually.

| Variable | Purpose |
|----------|---------|
| `KOBO_FSM_LAST_DOWNLOAD` | Timestamp of last FSM KoBo pull |
| `KOBO_FSM_LAST_RECORD_COUNT` | Number of records in last download |
| `KOBO_FSM_LAST_CSV` | Filename of last downloaded CSV |

---

## Setup Instructions

1. Copy the template below into `.env` at the project root
2. Fill in any blank values (tokens are auto-retrieved on first run if left empty)
3. Never commit `.env` to git

### Template

```ini
# ReliefWeb API
RELIEFWEB_API_BASE_URL=https://api.reliefweb.int/v2
RELIEFWEB_API_APPNAME=OCHA-HumanitarianAnalysis-M4P8Z1BqpeqpXGR8J

# GDACS API
GDACS_API_BASE_URL=https://www.gdacs.org/gdacsapi/api/1.0
GDACS_CONTENT_URL=https://www.gdacs.org/contentdata/resources
GDACS_SINLAKU_EVENT_ID=1001270
GDACS_SINLAKU_EPISODE_ID=16

# KoboToolbox — Solomon Islands NDMO
KOBO_SERVER_URL=https://eu.kobotoolbox.org
KOBO_USERNAME=slb_ndmo
KOBO_PASSWORD=slb@ndmo_1969
KOBO_API_TOKEN=2206e634300b32e0f900d2f5763a469fefb32493
KOBO_ASSET_UID=adxAV2kWRBU2xP3iSjkCuD

# KoboToolbox — FSM / Chuuk IMS
KOBO_FSM_SERVER_URL=https://eu.kobotoolbox.org
KOBO_FSM_USERNAME=admin_ims_fsm
KOBO_FSM_PASSWORD=Fsm@Kobo#ims$2o25TRs
KOBO_FSM_API_TOKEN=6c63ae0691a48f392c561677b20c0fe6ab594993
KOBO_FSM_ASSET_UID=ai7omZbiai255nrYeDrf9b
```
