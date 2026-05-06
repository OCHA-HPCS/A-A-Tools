"""Boundary loaders for Solomon Islands maps."""

import pandas as pd
import geopandas as gpd

from .core import ADM1_SHP, ADM2_SHP, ADM3_SHP, ADM0_SHP, SEVERITY_CSV

_CRS = "EPSG:4326"


def load_adm1() -> gpd.GeoDataFrame:
    """Load SLB ADM1 provinces (10 features)."""
    gdf = gpd.read_file(ADM1_SHP)
    if gdf.crs and gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(_CRS)
    return gdf


def load_adm2() -> gpd.GeoDataFrame:
    """Load SLB ADM2 constituencies (50 features)."""
    gdf = gpd.read_file(ADM2_SHP)
    if gdf.crs and gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(_CRS)
    return gdf


def load_adm3() -> gpd.GeoDataFrame:
    """Load SLB ADM3 wards (183 features)."""
    gdf = gpd.read_file(ADM3_SHP)
    if gdf.crs and gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(_CRS)
    return gdf


def load_adm0() -> gpd.GeoDataFrame:
    """Load SLB country outline."""
    gdf = gpd.read_file(ADM0_SHP)
    if gdf.crs and gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(_CRS)
    return gdf


def load_severity() -> pd.DataFrame:
    """Load Maila severity CSV with ward-level data.

    Expects columns: ward, province, constituency, severity_phase,
    severity_label, confidence, population_assessed
    """
    if not SEVERITY_CSV.exists():
        return pd.DataFrame()
    df = pd.read_csv(SEVERITY_CSV)
    df["severity_phase"] = pd.to_numeric(
        df["severity_phase"], errors="coerce").fillna(0).astype(int)
    return df


def merge_severity_to_provinces(gdf: gpd.GeoDataFrame,
                                sev: pd.DataFrame) -> gpd.GeoDataFrame:
    """Join max severity from ward data onto province boundaries.

    Aggregates ward-level severity to province-level (max phase).
    """
    if sev.empty:
        gdf["severity_phase"] = 0
        return gdf

    prov_sev = sev.groupby("province")["severity_phase"].max().reset_index()
    merged = gdf.merge(
        prov_sev,
        left_on="ADM1_NAME",
        right_on="province",
        how="left",
    )
    merged["severity_phase"] = merged["severity_phase"].fillna(0).astype(int)
    return merged
