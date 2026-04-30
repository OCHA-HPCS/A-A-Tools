"""Generate Chuuk analysis maps — data-driven from IDA pipeline outputs.

Usage:
    python generate_chuuk_analysis_maps.py                  # all suites
    python generate_chuuk_analysis_maps.py --suite severity
    python generate_chuuk_analysis_maps.py --suite ida
    python generate_chuuk_analysis_maps.py --suite satellite
    python generate_chuuk_analysis_maps.py --suite track
    python generate_chuuk_analysis_maps.py --suite all

Output: output/sinlaku-fsm/maps/chuuk/{suite}/*.png
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from shapely.geometry import LineString, Point

from mapping.core import (
    SEVERITY_COLORS, SEVERITY_LABELS, SAT_DAMAGE_COLORS, SSHS_COLORS,
    OCEAN_COLOR, BORDER_COLOR, DPI, OUTPUT_ROOT,
    TRACK_CSV, SAT_CSV, SAT_SUMMARY,
)
from mapping.boundaries import (
    load_adm2, load_adm1, load_adm0, load_context,
    load_severity, merge_severity,
)
from mapping.legend import severity_legend, sat_damage_legend, sshs_legend
from mapping.labels import add_labels
from mapping.attribution import add_attribution, add_footer
from mapping.basemap import (
    add_basemap, add_scalebar, add_north_arrow, add_inset_map,
    TILES_LIGHT, TILES_OCEAN,
)


# ════════════════════════════════════════════════════════════════
# HELPERS
# ════════════════════════════════════════════════════════════════

def _ensure_dir(suite: str) -> Path:
    d = OUTPUT_ROOT / suite
    d.mkdir(parents=True, exist_ok=True)
    return d


# A4 dimensions (inches) — orientation picked per map
_A4_PORT = (8.27, 11.69)   # portrait
_A4_LAND = (11.69, 8.27)   # landscape


def _a4_for_bounds(bounds):
    """Pick portrait or landscape A4 based on data bounding box shape."""
    w = bounds[2] - bounds[0]
    h = bounds[3] - bounds[1]
    return _A4_LAND if w > h else _A4_PORT


# Sub-region definitions — used by all suites for consistent cluster views
# Each entry: (slug, title_suffix, filter_fn, fontsize, pad_frac)
# figsize is auto-computed from data extent (portrait/landscape A4)
SUB_REGIONS = [
    ("overview",       "Chuuk State (All Municipalities)",
     lambda gdf: gdf.copy(),
     7, 0.05),
    ("lagoon",         "Chuuk Lagoon (Namoneas & Faichuk)",
     lambda gdf: gdf[gdf["MAIN_OUTER"] == "Main"].copy(),
     10, 0.03),
    ("mortlocks",      "Mortlocks Islands",
     lambda gdf: gdf[gdf["GROUP"] == "Mortlocks"].copy(),
     11, 0.03),
    ("nw_pattiw",      "Northwest: Pattiw Cluster",
     lambda gdf: gdf[(gdf["GROUP"] == "Northwest") &
                      (gdf["SUB_GROUP"] == "Pattiw")].copy(),
     11, 0.05),
    ("nw_namonuito",   "Northwest: Namonuito Cluster",
     lambda gdf: gdf[(gdf["GROUP"] == "Northwest") &
                      (gdf["SUB_GROUP"] == "Namonuito")].copy(),
     11, 0.05),
    ("nw_hall",        "Northwest: Hall Islands",
     lambda gdf: gdf[(gdf["GROUP"] == "Northwest") &
                      (gdf["SUB_GROUP"] == "Hall")].copy(),
     11, 0.05),
]


def _severity_color_list(gdf):
    """Return a list of fill colours matching gdf rows based on severity_phase."""
    return [SEVERITY_COLORS.get(int(p), SEVERITY_COLORS[0])
            for p in gdf["severity_phase"]]


# ── Load context layers once (lazy) ─────────────────────────────
_CTX_GDF = None

def _get_context_gdf():
    """Load a merged GeoDataFrame of all FSM states for inset maps."""
    global _CTX_GDF
    if _CTX_GDF is None:
        try:
            _CTX_GDF = load_adm1()
        except Exception:
            _CTX_GDF = load_adm2().dissolve()
    return _CTX_GDF


def _plot_choropleth(gdf, title, out_path, *,
                     color_col="severity_phase",
                     color_fn=None,
                     figsize=None,
                     fontsize=9,
                     pad_frac=0.20,
                     label_col="ADM2_NAME",
                     suffix_col=None,
                     legend_fn=None,
                     max_labels=None,
                     attribution_text=None,
                     map_id=None,
                     show_inset=True,
                     basemap=True):
    """Generic choropleth helper — MapAction-quality cartographic output."""
    bounds = gdf.total_bounds  # [minx, miny, maxx, maxy]
    if figsize is None:
        figsize = _a4_for_bounds(bounds)
    fig, ax = plt.subplots(1, 1, figsize=figsize)

    # Compute extent that fills the A4 page — match figure aspect ratio
    bounds = gdf.total_bounds  # [minx, miny, maxx, maxy]
    data_w = max(bounds[2] - bounds[0], 0.01)
    data_h = max(bounds[3] - bounds[1], 0.01)
    # Add small pad to data extent
    cx_map = (bounds[0] + bounds[2]) / 2
    cy_map = (bounds[1] + bounds[3]) / 2
    data_w *= (1 + pad_frac * 2)
    data_h *= (1 + pad_frac * 2)
    # Expand to match figure aspect ratio (portrait = taller)
    fig_aspect = figsize[1] / figsize[0]  # height/width of figure
    data_aspect = data_h / data_w
    if data_aspect < fig_aspect:
        # Data is wider than figure — expand height
        data_h = data_w * fig_aspect
    else:
        # Data is taller than figure — expand width
        data_w = data_h / fig_aspect
    ax.set_xlim(cx_map - data_w / 2, cx_map + data_w / 2)
    ax.set_ylim(cy_map - data_h / 2, cy_map + data_h / 2)

    # Basemap: Esri OceanBasemap — shows reef, lagoon, bathymetry
    # Pick zoom based on extent: overview needs fewer tiles
    _extent = max(data_w, data_h)
    _zoom = 8 if _extent > 3 else 9 if _extent > 1.5 else 10
    if basemap:
        try:
            add_basemap(ax, source=TILES_OCEAN, zoom=_zoom, alpha=0.85)
        except Exception:
            ax.set_facecolor(OCEAN_COLOR)
    else:
        ax.set_facecolor(OCEAN_COLOR)

    colors = color_fn(gdf) if color_fn else _severity_color_list(gdf)
    gdf.plot(ax=ax, color=colors, edgecolor=BORDER_COLOR, linewidth=0.8,
             zorder=2)

    add_labels(ax, gdf, name_col=label_col, fontsize=fontsize,
               suffix_col=suffix_col, max_labels=max_labels,
               color="#333333", halo=True)

    ax.set_title(title, fontsize=14, fontweight="bold", pad=15,
                 fontfamily="sans-serif")
    ax.grid(True, alpha=0.15, linestyle="--", linewidth=0.5)
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.tick_params(labelbottom=False, labelleft=False, length=0)

    if legend_fn:
        legend_fn(ax)
    else:
        phases = sorted(gdf[color_col].dropna().unique().astype(int))
        severity_legend(ax, phases=phases)

    # Scale bar + north arrow
    add_scalebar(ax)
    add_north_arrow(ax)

    # Inset location map (skip for overview — it IS the full view)
    if show_inset:
        try:
            ctx_gdf = _get_context_gdf()
            highlight = (
                ax.get_xlim()[0], ax.get_ylim()[0],
                ax.get_xlim()[1], ax.get_ylim()[1],
            )
            add_inset_map(fig, ax, ctx_gdf, highlight)
        except Exception:
            pass  # graceful degradation

    # Professional footer: sources + disclaimer + map ID + date
    add_footer(fig, sources=attribution_text, map_id=map_id)
    fig.subplots_adjust(left=0.02, right=0.98, top=0.92, bottom=0.08)

    fig.savefig(out_path, dpi=DPI, facecolor="white")
    plt.close(fig)
    print(f"  Saved: {out_path.relative_to(OUTPUT_ROOT.parent.parent.parent)}")


# ════════════════════════════════════════════════════════════════
# SUITE 1 — SEVERITY MAPS
# ════════════════════════════════════════════════════════════════

def generate_severity_maps():
    """Generate severity choropleth maps — all sources (IDA + Sat + SDR)."""
    print("── Severity maps ─────────────────────────────────────")
    out = _ensure_dir("severity")
    chuuk = merge_severity(load_adm2())

    # Build source breakdown for attribution
    src_counts = chuuk["source_type"].value_counts().to_dict()
    src_summary = ", ".join(f"{k}: {v}" for k, v in sorted(src_counts.items()) if k)
    print(f"  Source breakdown: {src_summary}")

    ATTR = ("Severity: IDA (IOM/DECEM) / Copernicus EMS / CDEOC SitReps · "
            "Boundaries: OCHA COD-AB (HDX)")

    count = 0
    for slug, title_suffix, filter_fn, fontsize, pad_frac in SUB_REGIONS:
        subset = filter_fn(chuuk)
        if subset.empty:
            continue
        _plot_choropleth(
            subset,
            f"Typhoon Sinlaku — {title_suffix}\n"
            "Municipality-Level Intersectoral Severity",
            out / f"chuuk_severity_{slug}.png",
            fontsize=fontsize, pad_frac=pad_frac,
            suffix_col="severity_phase",
            show_inset=False,
            attribution_text=ATTR,
            map_id=f"SEV-{count + 1:02d}",
        )
        count += 1

    print(f"  ✓ {count} severity maps in {out.relative_to(OUTPUT_ROOT.parent.parent.parent)}")


# ════════════════════════════════════════════════════════════════
# SUITE 2 — IDA ANALYSIS MAPS
# ════════════════════════════════════════════════════════════════

def _load_ida_sidecar() -> dict:
    """Load IDA summary JSON sidecar written by analyze_ida.py."""
    sidecar = (Path(__file__).resolve().parent.parent
               / "data" / "events" / "sinlaku-fsm"
               / "needs-assessment" / "chuuk_ida_summary.json")
    if not sidecar.exists():
        print(f"  Generating IDA sidecar: {sidecar.name}")
        _write_ida_sidecar()
    return json.loads(sidecar.read_text(encoding="utf-8"))


def _write_ida_sidecar():
    """Run the IDA aggregation to produce the JSON sidecar."""
    # Import IDA pipeline modules
    scripts_dir = str(Path(__file__).resolve().parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from ida.core import load_ida, load_pcodes, match_pc, si, apply_quality_flags
    from ida.dedup import detect_duplicates, flag_gps_issues

    def _si(v):
        r = si(v)
        return r if r is not None else 0

    recs = load_ida()
    pcm = load_pcodes()
    for r in recs:
        if r["state_clean"] == "Chuuk":
            info, mt = match_pc(r["municipality"], pcm)
            r["pcode"] = info["pcode"] if info else ""
            r["official"] = info["name"] if info else ""
            r["match"] = mt
            r["phase"] = info["phase"] if info else ""
            r["region"] = info["region"] if info else ""
            r["sub_group"] = info.get("sub_group", "") if info else ""
            r["main_outer"] = info.get("main_outer", "") if info else ""
        else:
            r.update(pcode="", official="", match="", region="",
                     sub_group="", main_outer="", phase="")

    apply_quality_flags(recs)
    detect_duplicates(recs)
    flag_gps_issues(recs)

    sinlaku = [r for r in recs if r["category"] == "Sinlaku"]
    deduped = [r for r in sinlaku if not r.get("is_duplicate")]

    # Aggregate per municipality
    from collections import defaultdict
    muni_agg = defaultdict(lambda: {
        "n": 0, "pop": 0, "hh": 0,
        "h_ok": 0, "h_minor": 0, "h_major": 0, "h_destroyed": 0,
        "displaced_pop": 0, "dead": 0, "injured": 0, "missing": 0,
        "pcode": "", "region": "", "sub_group": "", "main_outer": "",
    })
    for r in deduped:
        m = r.get("official") or r["municipality"]
        a = muni_agg[m]
        a["n"] += 1
        a["pop"] += _si(r.get("pop", 0))
        a["hh"] += _si(r.get("hh", 0))
        a["h_ok"] += _si(r.get("h_ok", 0))
        a["h_minor"] += _si(r.get("h_minor", 0))
        a["h_major"] += _si(r.get("h_major", 0))
        a["h_destroyed"] += _si(r.get("h_destroyed", 0))
        a["displaced_pop"] += _si(r.get("displaced_pop", 0))
        a["dead"] += _si(r.get("dead", 0))
        a["injured"] += _si(r.get("injured", 0))
        a["missing"] += _si(r.get("missing", 0))
        if not a["pcode"]:
            a["pcode"] = r.get("pcode", "")
            a["region"] = r.get("region", "")
            a["sub_group"] = r.get("sub_group", "")
            a["main_outer"] = r.get("main_outer", "")

    sidecar_path = (Path(__file__).resolve().parent.parent
                    / "data" / "events" / "sinlaku-fsm"
                    / "needs-assessment" / "chuuk_ida_summary.json")
    sidecar_path.parent.mkdir(parents=True, exist_ok=True)
    sidecar_path.write_text(
        json.dumps(dict(muni_agg), indent=2, ensure_ascii=False),
        encoding="utf-8")
    print(f"  Wrote: {sidecar_path.name} ({len(muni_agg)} municipalities)")


def generate_ida_maps():
    """Generate IDA field-data maps — sub-region views for each metric."""
    print("── IDA analysis maps ─────────────────────────────────")
    out = _ensure_dir("ida")
    ida_data = _load_ida_sidecar()
    chuuk = load_adm2()

    import matplotlib.patches as mpatches

    # Join IDA data onto geometry
    ida_df = pd.DataFrame.from_dict(ida_data, orient="index")
    ida_df.index.name = "municipality"
    ida_df = ida_df.reset_index()
    merged = chuuk.merge(ida_df, left_on="ADM2_NAME",
                         right_on="municipality", how="left")
    merged["n"] = merged["n"].fillna(0).astype(int)
    merged["has_data"] = (merged["n"] > 0).astype(int)

    # Pre-compute derived columns on full set
    for col in ["h_ok", "h_minor", "h_major", "h_destroyed",
                "pop", "displaced_pop", "hh"]:
        merged[col] = merged[col].fillna(0).astype(float)
    merged["h_total"] = (merged["h_ok"] + merged["h_minor"]
                         + merged["h_major"] + merged["h_destroyed"])
    merged["h_damage_pct"] = np.where(
        merged["h_total"] > 0,
        (merged["h_major"] + merged["h_destroyed"]) / merged["h_total"] * 100, 0)
    merged["disp_rate"] = np.where(
        merged["pop"] > 0,
        merged["displaced_pop"] / merged["pop"] * 100, 0)

    # ── Colour / legend functions ──────────────────────────────

    def _coverage_colors(gdf):
        return ["#4CAF50" if v else "#E0E0E0" for v in gdf["has_data"]]

    def _coverage_legend(ax):
        patches = [
            mpatches.Patch(facecolor="#4CAF50", edgecolor="black",
                           linewidth=0.5, label="IDA data available"),
            mpatches.Patch(facecolor="#E0E0E0", edgecolor="black",
                           linewidth=0.5, label="No IDA data"),
        ]
        ax.legend(handles=patches, loc="lower left", fontsize=8,
                  title="IDA Coverage", title_fontsize=9, framealpha=0.9)

    def _housing_colors(gdf):
        colors = []
        for pct in gdf["h_damage_pct"]:
            if pct >= 60:
                colors.append("#800000")
            elif pct >= 30:
                colors.append("#FF0000")
            elif pct > 0:
                colors.append("#FFC000")
            else:
                colors.append("#C6EFCE")
        return colors

    def _housing_legend(ax):
        patches = [
            mpatches.Patch(facecolor="#800000", edgecolor="black",
                           linewidth=0.5, label="≥60% destroyed/major"),
            mpatches.Patch(facecolor="#FF0000", edgecolor="black",
                           linewidth=0.5, label="30–59%"),
            mpatches.Patch(facecolor="#FFC000", edgecolor="black",
                           linewidth=0.5, label="1–29%"),
            mpatches.Patch(facecolor="#C6EFCE", edgecolor="black",
                           linewidth=0.5, label="0% / minimal"),
        ]
        ax.legend(handles=patches, loc="lower left", fontsize=8,
                  title="Housing Damage (Destroyed + Major)",
                  title_fontsize=9, framealpha=0.9)

    def _disp_colors(gdf):
        colors = []
        for rate in gdf["disp_rate"]:
            if rate >= 50:
                colors.append("#800000")
            elif rate >= 20:
                colors.append("#FF0000")
            elif rate > 0:
                colors.append("#FFC000")
            else:
                colors.append("#C6EFCE")
        return colors

    def _disp_legend(ax):
        patches = [
            mpatches.Patch(facecolor="#800000", edgecolor="black",
                           linewidth=0.5, label="≥50% displaced"),
            mpatches.Patch(facecolor="#FF0000", edgecolor="black",
                           linewidth=0.5, label="20–49%"),
            mpatches.Patch(facecolor="#FFC000", edgecolor="black",
                           linewidth=0.5, label="1–19%"),
            mpatches.Patch(facecolor="#C6EFCE", edgecolor="black",
                           linewidth=0.5, label="0% / none reported"),
        ]
        ax.legend(handles=patches, loc="lower left", fontsize=8,
                  title="Displacement Rate (% of assessed pop)",
                  title_fontsize=9, framealpha=0.9)

    # ── Metric definitions ─────────────────────────────────────
    # (prefix, title_line2, color_fn, legend_fn, suffix_col, use_has_data)
    IDA_METRICS = [
        ("coverage", "IDA Assessment Coverage",
         _coverage_colors, _coverage_legend, "has_data", False),
        ("housing", "Housing Damage (% Destroyed + Major)",
         _housing_colors, _housing_legend, "h_damage_pct", True),
        ("displacement", "Displacement Rate",
         _disp_colors, _disp_legend, "disp_rate", True),
    ]

    ATTR = "Source: IOM/DECEM IDA · Boundaries: OCHA COD-AB"
    count = 0

    for prefix, title_line2, color_fn, legend_fn, suffix_col, only_has_data in IDA_METRICS:
        base = merged if not only_has_data else merged[merged["has_data"] == 1].copy()

        for slug, title_suffix, filter_fn, fontsize, pad_frac in SUB_REGIONS:
            subset = filter_fn(base)
            if subset.empty:
                continue
            # For coverage, format suffix as count
            sfx = suffix_col
            if prefix == "coverage":
                n = int(subset["has_data"].sum())
                title = (f"Typhoon Sinlaku — {title_suffix}\n"
                         f"{title_line2} ({n} of {len(subset)} assessed)")
            else:
                title = f"Typhoon Sinlaku — {title_suffix}\n{title_line2}"

            _plot_choropleth(
                subset, title,
                out / f"chuuk_{prefix}_{slug}.png",
                color_fn=color_fn, legend_fn=legend_fn,
                fontsize=fontsize, pad_frac=pad_frac,
                suffix_col=sfx,
                attribution_text=ATTR,
                show_inset=(slug != "overview"),
                map_id=f"IDA-{count + 1:02d}",
            )
            count += 1

    # ── Population bubble maps (per sub-region) ────────────────
    has_data = merged[merged["has_data"] == 1].copy()

    import matplotlib.patheffects as pe
    _halo = [pe.withStroke(linewidth=3, foreground="white")]

    try:
        from adjustText import adjust_text
        _has_adj = True
    except ImportError:
        _has_adj = False

    for slug, title_suffix, filter_fn, fontsize, pad_frac in SUB_REGIONS:
        region_all = filter_fn(chuuk)        # all municipalities for background
        region_data = filter_fn(has_data)     # only those with IDA data
        if region_all.empty:
            continue

        bounds = region_all.total_bounds
        figsize = _a4_for_bounds(bounds)
        fig, ax = plt.subplots(figsize=figsize)

        # Compute extent matching figure aspect ratio
        data_w = max(bounds[2] - bounds[0], 0.01) * (1 + pad_frac * 2)
        data_h = max(bounds[3] - bounds[1], 0.01) * (1 + pad_frac * 2)
        cx_map = (bounds[0] + bounds[2]) / 2
        cy_map = (bounds[1] + bounds[3]) / 2
        fig_aspect = figsize[1] / figsize[0]
        data_aspect = data_h / data_w
        if data_aspect < fig_aspect:
            data_h = data_w * fig_aspect
        else:
            data_w = data_h / fig_aspect
        ax.set_xlim(cx_map - data_w / 2, cx_map + data_w / 2)
        ax.set_ylim(cy_map - data_h / 2, cy_map + data_h / 2)

        # Basemap: Esri OceanBasemap
        _extent = max(data_w, data_h)
        _zoom = 8 if _extent > 3 else 9 if _extent > 1.5 else 10
        try:
            add_basemap(ax, source=TILES_OCEAN, zoom=_zoom, alpha=0.85)
        except Exception:
            ax.set_facecolor(OCEAN_COLOR)

        # Municipality boundaries: fill assessed areas, grey for no-data
        region_nodata = region_all[~region_all["ADM2_NAME"].isin(
            region_data["ADM2_NAME"])] if not region_data.empty else region_all
        region_nodata.plot(ax=ax, color="#E0E0E0", edgecolor=BORDER_COLOR,
                           linewidth=0.8, zorder=1, alpha=0.7)
        if not region_data.empty:
            region_data.plot(ax=ax, color="#D4E8F7", edgecolor=BORDER_COLOR,
                             linewidth=0.8, zorder=1, alpha=0.7)

        if not region_data.empty:
            proj = region_data.to_crs(epsg=3857)
            centroids = proj.geometry.centroid.to_crs(epsg=4326)
            max_pop = region_data["pop"].max() if region_data["pop"].max() > 0 else 1
            sizes = (region_data["pop"] / max_pop * 800).clip(lower=30)

            ax.scatter(centroids.x, centroids.y, s=sizes,
                       c="#2196F3", alpha=0.55, edgecolors="white",
                       linewidth=0.8, zorder=3)

            # Place labels with adjustText leader lines
            texts = []
            for i, (_, row) in enumerate(region_data.iterrows()):
                t = ax.text(
                    centroids.iloc[i].x, centroids.iloc[i].y,
                    f"{row['ADM2_NAME']}\n({int(row['pop']):,})",
                    fontsize=fontsize - 1, ha="center", va="bottom",
                    fontweight="bold", fontfamily="sans-serif",
                    color="#333333",
                    path_effects=_halo, zorder=5)
                texts.append(t)

            if _has_adj and texts:
                adjust_text(
                    texts, ax=ax,
                    arrowprops=dict(arrowstyle="-", color="#666666", lw=0.8),
                    expand=(1.2, 1.4),
                    force_text=(0.8, 1.0),
                    force_points=(0.5, 0.6),
                )

        ax.set_title(f"Typhoon Sinlaku — {title_suffix}\n"
                     "Assessed Population by Municipality",
                     fontsize=14, fontweight="bold", pad=15,
                     fontfamily="sans-serif")
        ax.grid(True, alpha=0.15, linestyle="--", linewidth=0.5)
        ax.set_xlabel("")
        ax.set_ylabel("")
        ax.tick_params(labelbottom=False, labelleft=False, length=0)

        add_scalebar(ax)
        add_north_arrow(ax)

        # Inset for non-overview views
        if slug != "overview":
            try:
                ctx_gdf = _get_context_gdf()
                highlight = (ax.get_xlim()[0], ax.get_ylim()[0],
                             ax.get_xlim()[1], ax.get_ylim()[1])
                add_inset_map(fig, ax, ctx_gdf, highlight)
            except Exception:
                pass

        add_footer(fig, sources=ATTR, map_id=f"POP-{count + 1:02d}")
        fig.subplots_adjust(left=0.02, right=0.98, top=0.92, bottom=0.08)
        pop_path = out / f"chuuk_population_{slug}.png"
        fig.savefig(pop_path, dpi=DPI, facecolor="white")
        plt.close(fig)
        print(f"  Saved: {pop_path.relative_to(OUTPUT_ROOT.parent.parent.parent)}")
        count += 1

    print(f"  ✓ {count} IDA maps in {out.relative_to(OUTPUT_ROOT.parent.parent.parent)}")


# ════════════════════════════════════════════════════════════════
# SUITE 3 — SATELLITE IMAGERY MAPS
# ════════════════════════════════════════════════════════════════

def generate_satellite_maps():
    """Generate 3 satellite damage maps from Copernicus EMS data."""
    print("── Satellite imagery maps ────────────────────────────")
    out = _ensure_dir("sat-imagery")
    chuuk = load_adm2()
    sat = pd.read_csv(SAT_CSV)

    SAT_ATTR = ("Copernicus EMS © European Union · "
                "Boundaries: OCHA COD-AB")

    # Map 1: Damage points colour-coded by grade
    fig, ax = plt.subplots(figsize=_A4_PORT)
    bb = json.loads(SAT_SUMMARY.read_text())["bounding_box"]
    pad = 0.005
    ax.set_xlim(bb["min_lon"] - pad, bb["max_lon"] + pad)
    ax.set_ylim(bb["min_lat"] - pad, bb["max_lat"] + pad)
    try:
        add_basemap(ax, source=TILES_OCEAN, zoom=12, alpha=0.85)
    except Exception:
        ax.set_facecolor(OCEAN_COLOR)

    # Only plot & label municipalities within the satellite bounding box
    from shapely.geometry import box as _shp_box
    _sat_bbox = _shp_box(bb["min_lon"] - pad, bb["min_lat"] - pad,
                         bb["max_lon"] + pad, bb["max_lat"] + pad)
    _vis_chuuk = chuuk[chuuk.intersects(_sat_bbox)].copy()

    _vis_chuuk.plot(ax=ax, color="#F5F5F5", edgecolor=BORDER_COLOR,
               linewidth=0.8, zorder=1, alpha=0.7)

    for grade, color in SAT_DAMAGE_COLORS.items():
        subset = sat[sat["damage_grade"] == grade]
        ax.scatter(subset["longitude"], subset["latitude"],
                   c=color, s=8, alpha=0.7, edgecolors="black",
                   linewidth=0.2, zorder=3, label=grade)

    add_labels(ax, _vis_chuuk, fontsize=7, adjust=True)
    ax.set_title("Typhoon Sinlaku — Copernicus EMS Satellite Damage\n"
                 f"({len(sat)} structures assessed — Chuuk Lagoon)",
                 fontsize=14, fontweight="bold", pad=15,
                 fontfamily="sans-serif")
    ax.grid(True, alpha=0.15, linestyle="--", linewidth=0.5)
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.tick_params(labelbottom=False, labelleft=False, length=0)

    sat_damage_legend(ax)
    add_scalebar(ax)
    add_north_arrow(ax)
    add_footer(fig, sources=SAT_ATTR, map_id="SAT-01")
    fig.subplots_adjust(left=0.02, right=0.98, top=0.92, bottom=0.08)
    p1 = out / "chuuk_sat_damage_points.png"
    fig.savefig(p1, dpi=DPI, facecolor="white")
    plt.close(fig)
    print(f"  Saved: {p1.relative_to(OUTPUT_ROOT.parent.parent.parent)}")

    # Map 2: Damage density heatmap (hex-bin)
    fig, ax = plt.subplots(figsize=_A4_PORT)
    ax.set_xlim(bb["min_lon"] - pad, bb["max_lon"] + pad)
    ax.set_ylim(bb["min_lat"] - pad, bb["max_lat"] + pad)
    try:
        add_basemap(ax, source=TILES_OCEAN, zoom=12, alpha=0.85)
    except Exception:
        ax.set_facecolor(OCEAN_COLOR)
    _vis_chuuk.plot(ax=ax, color="#F5F5F5", edgecolor=BORDER_COLOR,
               linewidth=0.8, zorder=1, alpha=0.5)

    hb = ax.hexbin(sat["longitude"], sat["latitude"],
                   gridsize=25, cmap="YlOrRd", mincnt=1,
                   alpha=0.8, zorder=2)
    plt.colorbar(hb, ax=ax, shrink=0.6, label="Structures per hex cell")

    add_labels(ax, _vis_chuuk[_vis_chuuk["MAIN_OUTER"] == "Main"],
               fontsize=7, adjust=True)
    ax.set_title("Typhoon Sinlaku — Satellite Damage Density\n"
                 "(Copernicus EMS — Chuuk Lagoon)",
                 fontsize=14, fontweight="bold", pad=15,
                 fontfamily="sans-serif")
    ax.grid(True, alpha=0.15, linestyle="--", linewidth=0.5)
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.tick_params(labelbottom=False, labelleft=False, length=0)

    add_scalebar(ax)
    add_north_arrow(ax)
    add_footer(fig, sources=SAT_ATTR, map_id="SAT-02")
    fig.subplots_adjust(left=0.02, right=0.98, top=0.92, bottom=0.08)
    p2 = out / "chuuk_sat_damage_heatmap.png"
    fig.savefig(p2, dpi=DPI, facecolor="white")
    plt.close(fig)
    print(f"  Saved: {p2.relative_to(OUTPUT_ROOT.parent.parent.parent)}")

    # Map 3: IDA vs Satellite comparison (dual panel)
    # Spatial join satellite points to ADM2
    sat_gdf = gpd.GeoDataFrame(
        sat,
        geometry=gpd.points_from_xy(sat["longitude"], sat["latitude"]),
        crs="EPSG:4326")
    joined = gpd.sjoin(sat_gdf, chuuk[["ADM2_NAME", "geometry"]],
                       how="left", predicate="within")
    sat_by_muni = (joined.groupby("ADM2_NAME")
                   .agg(sat_destroyed=("damage_grade",
                                       lambda x: (x == "Destroyed").sum()),
                        sat_total=("damage_grade", "count"))
                   .reset_index())

    # Load IDA sidecar for destroyed counts
    try:
        ida_data = _load_ida_sidecar()
        ida_df = pd.DataFrame.from_dict(ida_data, orient="index")
        ida_df.index.name = "municipality"
        ida_df = ida_df.reset_index()
    except Exception:
        ida_df = pd.DataFrame(columns=["municipality", "h_destroyed"])

    comp = chuuk.merge(sat_by_muni, on="ADM2_NAME", how="left")
    comp = comp.merge(ida_df[["municipality", "h_destroyed"]],
                      left_on="ADM2_NAME", right_on="municipality",
                      how="left")
    comp["sat_destroyed"] = comp["sat_destroyed"].fillna(0).astype(int)
    comp["h_destroyed"] = comp["h_destroyed"].fillna(0).astype(int)

    # Only lagoon municipalities (satellite coverage area)
    lagoon = comp[comp["MAIN_OUTER"] == "Main"].copy()

    import matplotlib.patches as mpatches

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=_A4_LAND)
    for ax, col, title_text, cmap_name in [
        (ax1, "h_destroyed", "IDA — Houses Destroyed\n(field-reported)", "Reds"),
        (ax2, "sat_destroyed",
         "Satellite — Structures Destroyed\n(Copernicus EMS)", "Reds"),
    ]:
        ax.set_xlim(bb["min_lon"] - pad, bb["max_lon"] + pad)
        ax.set_ylim(bb["min_lat"] - pad, bb["max_lat"] + pad)
        try:
            add_basemap(ax, source=TILES_OCEAN, zoom=10, alpha=0.85)
        except Exception:
            ax.set_facecolor(OCEAN_COLOR)
        max_val = max(lagoon[col].max(), 1)
        colors = plt.cm.get_cmap(cmap_name)(lagoon[col] / max_val)
        lagoon.plot(ax=ax, color=colors, edgecolor=BORDER_COLOR,
                    linewidth=0.8, zorder=2)
        add_labels(ax, lagoon, fontsize=8, suffix_col=col, adjust=True)
        ax.set_title(title_text, fontsize=12, fontweight="bold",
                     fontfamily="sans-serif")
        ax.grid(True, alpha=0.15, linestyle="--", linewidth=0.5)
        ax.set_xlabel("")
        ax.set_ylabel("")
        ax.tick_params(labelbottom=False, labelleft=False, length=0)

    fig.suptitle("Typhoon Sinlaku — IDA vs Satellite: Destroyed Structures\n"
                 "(Chuuk Lagoon municipalities)",
                 fontsize=14, fontweight="bold", y=0.98,
                 fontfamily="sans-serif")
    add_footer(fig,
               sources="IDA: IOM/DECEM · "
                       "Satellite: Copernicus EMS © EU · "
                       "Boundaries: OCHA COD-AB",
               map_id="SAT-03")
    fig.subplots_adjust(left=0.02, right=0.98, top=0.92, bottom=0.08)
    p3 = out / "chuuk_sat_vs_ida.png"
    fig.savefig(p3, dpi=DPI, facecolor="white")
    plt.close(fig)
    print(f"  Saved: {p3.relative_to(OUTPUT_ROOT.parent.parent.parent)}")

    print(f"  ✓ 3 satellite maps in {out.relative_to(OUTPUT_ROOT.parent.parent.parent)}")


# ════════════════════════════════════════════════════════════════
# SUITE 4 — TRACK MAPS
# ════════════════════════════════════════════════════════════════

def generate_track_maps():
    """Generate 2 storm track maps from JTWC best-track CSV."""
    print("── Track maps ────────────────────────────────────────")
    out = _ensure_dir("track")
    track = pd.read_csv(TRACK_CSV)
    track["dt"] = pd.to_datetime(track["datetime"])

    chuuk = merge_severity(load_adm2())
    adm1 = load_adm1()
    ctx = load_context()

    import matplotlib.patheffects as pe
    import matplotlib.patches as mpatches
    _halo_track = [pe.withStroke(linewidth=3, foreground="white")]

    # ── Map 1: Regional track (formation → extratropical) ──────
    fig, ax = plt.subplots(figsize=_A4_PORT)
    # Set extent first: cover full track with padding
    ax.set_xlim(track["lon"].min() - 2, track["lon"].max() + 2)
    ax.set_ylim(track["lat"].min() - 2, track["lat"].max() + 2)
    lon_span = (track["lon"].max() - track["lon"].min()) + 4
    _trk_zoom = 6 if lon_span > 15 else 7 if lon_span > 8 else 8
    try:
        add_basemap(ax, source=TILES_OCEAN, zoom=_trk_zoom, alpha=0.85)
    except Exception:
        ax.set_facecolor(OCEAN_COLOR)

    # Context boundaries
    for label, gdf in [("FSM", adm1), ("Guam", ctx["guam"]),
                        ("CNMI", ctx["cnmi"])]:
        gdf.plot(ax=ax, color="#F5F5F5", edgecolor=BORDER_COLOR,
                 linewidth=0.8, zorder=1, alpha=0.7)
        cx = gdf.geometry.centroid.x.mean()
        cy = gdf.geometry.centroid.y.mean()
        ax.text(cx, cy, label, fontsize=10, ha="center", va="center",
                fontweight="bold", color="#333333",
                fontfamily="sans-serif",
                path_effects=_halo_track,
                zorder=4)

    # Draw track line segments with direction arrows
    for i in range(len(track) - 1):
        r1, r2 = track.iloc[i], track.iloc[i + 1]
        cat = r1["category"]
        color = SSHS_COLORS.get(cat, "#999999")
        ax.annotate("",
                    xy=(r2["lon"], r2["lat"]),
                    xytext=(r1["lon"], r1["lat"]),
                    arrowprops=dict(arrowstyle="->",
                                    color=color, lw=2.5,
                                    shrinkA=0, shrinkB=0,
                                    mutation_scale=15),
                    zorder=3)

    # Track position markers
    for _, r in track.iterrows():
        cat = r["category"]
        color = SSHS_COLORS.get(cat, "#999999")
        marker = "*" if r.get("is_peak") else "o"
        size = 120 if r.get("is_peak") else 30
        ax.scatter(r["lon"], r["lat"], c=color, s=size,
                   marker=marker, edgecolors="black", linewidth=0.5,
                   zorder=4)

    # Date labels at selected positions
    for _, r in track.iterrows():
        dt = r["dt"]
        if dt.hour == 0:  # label at 00Z
            label = f"{dt.strftime('%d %b')}\n{r['category']} ({int(r['wind_kt'])}kt)"
            ax.annotate(label, xy=(r["lon"], r["lat"]),
                        xytext=(15, 10), textcoords="offset points",
                        fontsize=6, color="#333333",
                        bbox=dict(boxstyle="round,pad=0.2", fc="white",
                                  ec="grey", alpha=0.45),
                        arrowprops=dict(arrowstyle="-", color="grey",
                                        lw=0.5))

    # Peak intensity annotation
    peak = track[track["is_peak"] == True]
    if not peak.empty:
        p = peak.iloc[0]
        ax.annotate(
            f"Peak: {p['category']} ({int(p['wind_kt'])}kt / "
            f"{int(p['wind_kmh'])}km/h)",
            xy=(p["lon"], p["lat"]),
            xytext=(-80, 30), textcoords="offset points",
            fontsize=9, fontweight="bold", color="#800000",
            arrowprops=dict(arrowstyle="->", color="#800000", lw=1.5),
            bbox=dict(boxstyle="round,pad=0.3", fc="#FFF3E0", ec="#800000"))

    ax.set_title("Typhoon Sinlaku (04W) — Storm Track\n"
                 f"JTWC Best Track · {track['dt'].iloc[0].strftime('%d %b')} – "
                 f"{track['dt'].iloc[-1].strftime('%d %b %Y')}",
                 fontsize=14, fontweight="bold", pad=15,
                 fontfamily="sans-serif")
    ax.grid(True, alpha=0.15, linestyle="--", linewidth=0.5)
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.tick_params(labelbottom=False, labelleft=False, length=0)

    sshs_legend(ax, loc="upper left")
    add_scalebar(ax)
    add_north_arrow(ax)
    add_footer(fig,
               sources="Track: JTWC via GDACS · Boundaries: OCHA COD-AB · "
                       "GLIDE: TC-2026-000050-FSM",
               map_id="TRK-01")
    fig.subplots_adjust(left=0.02, right=0.98, top=0.92, bottom=0.08)
    p1 = out / "sinlaku_track_regional.png"
    fig.savefig(p1, dpi=DPI, facecolor="white")
    plt.close(fig)
    print(f"  Saved: {p1.relative_to(OUTPUT_ROOT.parent.parent.parent)}")

    # ── Map 2: Chuuk zoom with severity overlay ────────────────
    _chuuk_figsize = _A4_LAND
    fig, ax = plt.subplots(figsize=_chuuk_figsize)
    bounds = chuuk.total_bounds
    pad = 0.3
    # Expand extent to match landscape aspect ratio — fill the page
    data_w = (bounds[2] - bounds[0]) + 2 * pad
    data_h = (bounds[3] - bounds[1]) + 2 * pad
    cx_map = (bounds[0] + bounds[2]) / 2
    cy_map = (bounds[1] + bounds[3]) / 2
    fig_aspect = _chuuk_figsize[0] / _chuuk_figsize[1]  # landscape: wider
    data_aspect = data_w / data_h
    if data_aspect < fig_aspect:
        data_w = data_h * fig_aspect
    else:
        data_h = data_w / fig_aspect
    ax.set_xlim(cx_map - data_w / 2, cx_map + data_w / 2)
    ax.set_ylim(cy_map - data_h / 2, cy_map + data_h / 2)
    _cz_span = max(data_w, data_h)
    _cz_zoom = 8 if _cz_span > 3 else 9 if _cz_span > 1.5 else 10
    try:
        add_basemap(ax, source=TILES_OCEAN, zoom=_cz_zoom, alpha=0.85)
    except Exception:
        ax.set_facecolor(OCEAN_COLOR)

    # Severity choropleth
    colors = _severity_color_list(chuuk)
    chuuk.plot(ax=ax, color=colors, edgecolor=BORDER_COLOR,
               linewidth=0.8, zorder=2)
    add_labels(ax, chuuk, fontsize=7, suffix_col="severity_phase",
               adjust=True)

    # Track overlay (portion near Chuuk)
    bounds = chuuk.total_bounds
    near_mask = (
        (track["lat"].between(bounds[1] - 3, bounds[3] + 3)) &
        (track["lon"].between(bounds[0] - 3, bounds[2] + 3))
    )
    track_near = track[near_mask]

    # Use the full track for line segments so the track extends
    # beyond the Chuuk zoom to the map edge (matplotlib clips).
    track_ext = track

    # Wind-radius circles at closest approach (Apr 10 12Z)
    closest = track[track["datetime"] == "2026-04-10 12Z"]
    if not closest.empty:
        cp = closest.iloc[0]
        from matplotlib.patches import Circle as MplCircle
        # TS-force wind radius ~150 nm ≈ 2.5°
        ts_fill = MplCircle((cp["lon"], cp["lat"]), 2.5,
                            fill=True, facecolor="#00B050",
                            edgecolor="#00B050", linewidth=1.5,
                            linestyle="--", alpha=0.06, zorder=1)
        ts_line = MplCircle((cp["lon"], cp["lat"]), 2.5,
                            fill=False, edgecolor="#00B050",
                            linewidth=1.5, linestyle="--", alpha=0.6, zorder=3)
        ax.add_patch(ts_fill)
        ax.add_patch(ts_line)
        # Gale-force wind radius ~250 nm ≈ 4.2°
        gale_line = MplCircle((cp["lon"], cp["lat"]), 4.2,
                              fill=False, edgecolor="#00B050",
                              linewidth=1.0, linestyle=":", alpha=0.4, zorder=3)
        ax.add_patch(gale_line)

    if len(track_near) >= 2:
        # Draw line segments using full track with ax.plot (clips
        # properly to axes bounds, unlike FancyArrowPatch/annotate)
        for i in range(len(track_ext) - 1):
            r1, r2 = track_ext.iloc[i], track_ext.iloc[i + 1]
            color = SSHS_COLORS.get(r1["category"], "#999999")
            ax.plot([r1["lon"], r2["lon"]], [r1["lat"], r2["lat"]],
                    color=color, linewidth=3, solid_capstyle="round",
                    zorder=5, clip_on=True)
        for _, r in track_near.iterrows():
            color = SSHS_COLORS.get(r["category"], "#999999")
            is_00z = "00Z" in str(r["datetime"])
            size = 70 if is_00z else 25
            ax.scatter(r["lon"], r["lat"], c=color, s=size,
                       edgecolors="black", linewidth=0.5, zorder=6)

        # Date / category labels at 00Z positions
        for _, r in track_near.iterrows():
            if "00Z" in str(r["datetime"]):
                dt_short = r["datetime"][5:10]   # e.g. "04-10"
                kt = int(r["wind_kt"])
                cat = r["category"]
                ax.annotate(
                    f"{dt_short}\n{kt}kt ({cat})",
                    xy=(r["lon"], r["lat"]),
                    xytext=(-50, -12), textcoords="offset points",
                    fontsize=6.5, fontweight="bold", color="#333333",
                    bbox=dict(boxstyle="round,pad=0.2", fc="white",
                              ec="grey", alpha=0.45),
                    arrowprops=dict(arrowstyle="-", color="grey", lw=0.5),
                    zorder=8)

    # Region cluster labels
    _region_labels = [
        (151.85, 7.45, "CHUUK\nLAGOON", 9),
        (149.8, 7.3, "Pattiw\n(NW)", 7.5),
        (150.3, 8.7, "Namonuito\n(NW)", 7.5),
        (152.3, 8.5, "Hall\n(NW)", 7.5),
        (153.5, 5.8, "Mortlocks", 7.5),
    ]
    for rlon, rlat, rlabel, rfs in _region_labels:
        ax.annotate(rlabel, (rlon, rlat), fontsize=rfs, fontweight="bold",
                    ha="center", va="center", color="#777777",
                    fontstyle="italic", fontfamily="sans-serif",
                    alpha=0.55, zorder=4)

    ax.set_title("Typhoon Sinlaku — Chuuk State\n"
                 "Municipality Severity with Storm Track Overlay",
                 fontsize=14, fontweight="bold", pad=15,
                 fontfamily="sans-serif")
    ax.grid(True, alpha=0.15, linestyle="--", linewidth=0.5)
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.tick_params(labelbottom=False, labelleft=False, length=0)

    # Combined legend: severity + track + wind radii
    from matplotlib.lines import Line2D as _L2D
    sev_phases = sorted(chuuk["severity_phase"].dropna().unique().astype(int))
    leg_handles = [
        mpatches.Patch(facecolor=SEVERITY_COLORS[p], edgecolor="black",
                       linewidth=0.5,
                       label=SEVERITY_LABELS.get(p, f"Phase {p}"))
        for p in sev_phases if p > 0
    ]
    leg_handles.append(_L2D([0], [0], color="none", label=""))  # spacer
    leg_handles.append(_L2D([0], [0], linestyle="--", color="#00B050",
                            linewidth=1.5,
                            label="TS-force wind radius (~150 nm)"))
    leg_handles.append(_L2D([0], [0], linestyle=":", color="#00B050",
                            linewidth=1.0,
                            label="Gale-force wind radius (~250 nm)"))
    if len(track_near) > 0:
        seen_cats = []
        for c in ["TD", "TS", "C1", "C2", "C3", "C4"]:
            if c in set(track_near["category"]):
                seen_cats.append(c)
        for c in seen_cats:
            leg_handles.append(
                _L2D([0], [0], marker="o", color=SSHS_COLORS[c],
                     markerfacecolor=SSHS_COLORS[c],
                     markeredgecolor="black", markersize=6, linewidth=2,
                     label=f"Track: {c}"))
    ax.legend(handles=leg_handles, loc="lower left", fontsize=6.5,
              framealpha=0.9, title="Severity / Track",
              title_fontsize=7.5)

    add_scalebar(ax)
    add_north_arrow(ax)
    add_footer(fig,
               sources="Track: JTWC via GDACS · "
                       "Severity: IDA (IOM/DECEM) / Copernicus EMS / CDEOC SitReps · "
                       "Boundaries: OCHA COD-AB (HDX)",
               map_id="TRK-02")
    fig.subplots_adjust(left=0.02, right=0.98, top=0.92, bottom=0.08)
    p2 = out / "sinlaku_track_chuuk.png"
    fig.savefig(p2, dpi=DPI, facecolor="white")
    plt.close(fig)
    print(f"  Saved: {p2.relative_to(OUTPUT_ROOT.parent.parent.parent)}")

    print(f"  ✓ 2 track maps in {out.relative_to(OUTPUT_ROOT.parent.parent.parent)}")


# ════════════════════════════════════════════════════════════════
# MAIN — CLI ENTRY POINT
# ════════════════════════════════════════════════════════════════

SUITES = {
    "severity":  generate_severity_maps,
    "ida":       generate_ida_maps,
    "satellite": generate_satellite_maps,
    "track":     generate_track_maps,
}


def main():
    parser = argparse.ArgumentParser(
        description="Generate Chuuk analysis maps (data-driven)")
    parser.add_argument("--suite", choices=[*SUITES.keys(), "all"],
                        default="all",
                        help="Which map suite to generate (default: all)")
    args = parser.parse_args()

    print(f"Output root: {OUTPUT_ROOT}")
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

    if args.suite == "all":
        for name, fn in SUITES.items():
            fn()
    else:
        SUITES[args.suite]()

    print("\nDone.")


if __name__ == "__main__":
    main()
