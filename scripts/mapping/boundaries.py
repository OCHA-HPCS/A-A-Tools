"""Boundary loaders — single source of truth for geometry data."""

import pandas as pd
import geopandas as gpd

from .core import (
    ADM2_SHP, ADM1_GEOJSON, ADM0_GEOJSON,
    GUM_GEOJSON, MNP_GEOJSON, POP_CSV,
    SEVERITY_CSV, normalize_name,
)

_CRS = "EPSG:4326"


def load_adm2(state: str = "Chuuk") -> gpd.GeoDataFrame:
    """Load FSM ADM2 municipalities, optionally filtered to one state.

    Columns: ADM2_PCODE, ADM2_NAME, ADM1_PCODE, ADM1NAME,
             MAIN_OUTER, GROUP, SUB_GROUP, geometry
    """
    gdf = gpd.read_file(ADM2_SHP)
    if gdf.crs and gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(_CRS)
    if state:
        gdf = gdf[gdf["ADM1NAME"] == state].copy()
    gdf = gdf.reset_index(drop=True)
    return gdf


def load_adm1() -> gpd.GeoDataFrame:
    """Load FSM ADM1 states (4 features)."""
    gdf = gpd.read_file(ADM1_GEOJSON)
    if gdf.crs and gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(_CRS)
    return gdf


def load_adm0() -> gpd.GeoDataFrame:
    """Load FSM country outline."""
    gdf = gpd.read_file(ADM0_GEOJSON)
    if gdf.crs and gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(_CRS)
    return gdf


def load_context() -> dict[str, gpd.GeoDataFrame]:
    """Load Guam + CNMI outlines for regional context maps."""
    return {
        "guam": gpd.read_file(GUM_GEOJSON).to_crs(_CRS),
        "cnmi": gpd.read_file(MNP_GEOJSON).to_crs(_CRS),
    }


def load_severity() -> pd.DataFrame:
    """Load Chuuk severity CSV with normalised names for shapefile joins.

    Returns DataFrame with columns: adm2_name, adm2_name_shp,
    adm2_pcode, severity_phase, severity_label, region, sub_group,
    main_outer, population_2024_est, justification
    """
    df = pd.read_csv(SEVERITY_CSV)
    df["adm2_name_shp"] = df["adm2_name"].map(normalize_name)
    df["severity_phase"] = pd.to_numeric(df["severity_phase"], errors="coerce")
    # Ensure source_type column exists (added by _add_source_type.py)
    if "source_type" not in df.columns:
        df["source_type"] = ""
    return df


def load_population() -> pd.DataFrame:
    """Load ADM2 population CSV (2010 census).

    Normalises column names to match shapefile convention.
    """
    df = pd.read_csv(POP_CSV)
    df = df.rename(columns={
        "adm2_Pcode": "ADM2_PCODE",
        "adm2_Name": "ADM2_NAME",
        "adm1_Pcode": "ADM1_PCODE",
        "adm1Name": "ADM1NAME",
        "Main_Outer": "MAIN_OUTER",
        "Region": "GROUP",
        "Sub_Region": "SUB_GROUP",
        "T_TL": "pop_total",
    })
    return df


def merge_severity(gdf: gpd.GeoDataFrame,
                   sev: pd.DataFrame | None = None,
                   ) -> gpd.GeoDataFrame:
    """Join severity phases onto an ADM2 GeoDataFrame.

    Joins on ADM2_NAME ↔ adm2_name_shp.  Municipalities with no
    severity data get phase 0 (not assessed).
    """
    if sev is None:
        sev = load_severity()
    cols = ["adm2_name_shp", "severity_phase", "severity_label",
            "justification"]
    if "source_type" in sev.columns:
        cols.append("source_type")
    merged = gdf.merge(
        sev[cols],
        left_on="ADM2_NAME",
        right_on="adm2_name_shp",
        how="left",
    )
    merged["severity_phase"] = merged["severity_phase"].fillna(0).astype(int)
    if "source_type" not in merged.columns:
        merged["source_type"] = ""
    merged["source_type"] = merged["source_type"].fillna("")
    return merged
