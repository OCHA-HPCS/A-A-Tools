# Mapping Research Analysis — Affected Area Maps for SA Reports

## Objective

Generate simple, static affected-area maps colour-coded by JIAF severity level (1–5) at province (Admin 1) level for insertion into humanitarian Situation Analysis reports as PNG/SVG images. Must cover Papua New Guinea and Solomon Islands.

---

## 1. Recommended Approach: Python + GeoPandas + Matplotlib

The simplest, most reproducible approach for static choropleth maps suitable for report insertion. No cloud services, no API keys, no web servers required.

### Core Stack

| Library | Purpose | Install |
|---|---|---|
| **geopandas** | Load shapefiles/GeoJSON, spatial joins, choropleth rendering | `pip install geopandas` |
| **matplotlib** | Static map rendering, export to PNG/SVG/PDF | (included with geopandas) |
| **shapely** | Geometry operations (dependency of geopandas) | (auto-installed) |
| **fiona** | Read/write geospatial file formats | (auto-installed) |
| **contextily** *(optional)* | Add basemap tiles (OpenStreetMap etc.) behind choropleth | `pip install contextily` |
| **mapclassify** *(optional)* | Classification schemes for choropleth breaks | `pip install mapclassify` |

### Workflow

```
1. Download admin boundary shapefiles (COD-AB from HDX)
2. Create a CSV/dict with province names + JIAF severity scores
3. Load shapefile with geopandas → GeoDataFrame
4. Merge severity data by province name/p-code
5. Plot choropleth with severity colour scale
6. Add labels, legend, title, scale bar
7. Export as PNG (for Word/PDF) or SVG (for vector quality)
```

### Example Code Skeleton

```python
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

# 1. Load admin boundaries
png_adm1 = gpd.read_file("data/png_admbnda_adm1.shp")
slb_adm1 = gpd.read_file("data/slb_admbnda_adm1.shp")

# 2. Define severity data (province name → JIAF phase)
severity = {
    "East New Britain": 3,
    "Autonomous Region of Bougainville": 4,
    "Milne Bay": 4,
    "West New Britain": 2,
    "Morobe": 2,
    "Oro": 2,
    "New Ireland": 2,
    "Western": 3,
    "Choiseul": 3,
    "Isabel": 2,
    "Guadalcanal": 2,
}

# 3. Map severity to GeoDataFrame
png_adm1["severity"] = png_adm1["ADM1_EN"].map(severity).fillna(0)
slb_adm1["severity"] = slb_adm1["ADM1_EN"].map(severity).fillna(0)

# 4. Define JIAF colour scale
jiaf_colors = {
    0: "#E0E0E0",  # Not affected (grey)
    1: "#FFF9C4",  # Phase 1 - Minimal impact (pale yellow)
    2: "#FFE082",  # Phase 2 - Low impact (amber)
    3: "#FFB74D",  # Phase 3 - Moderate impact (light orange)
    4: "#FF8A65",  # Phase 4 - High impact (medium orange)
    5: "#E65100",  # Phase 5 - Extreme impact (deep orange)
}

# 5. Plot
fig, axes = plt.subplots(1, 2, figsize=(20, 10))

for ax, gdf, title in [(axes[0], png_adm1, "Papua New Guinea"),
                         (axes[1], slb_adm1, "Solomon Islands")]:
    gdf.plot(
        column="severity",
        ax=ax,
        cmap=None,
        color=[jiaf_colors.get(s, "#E0E0E0") for s in gdf["severity"]],
        edgecolor="black",
        linewidth=0.5,
    )
    # Add province labels
    for idx, row in gdf.iterrows():
        if row["severity"] > 0:
            ax.annotate(
                row["ADM1_EN"],
                xy=(row.geometry.centroid.x, row.geometry.centroid.y),
                fontsize=7, ha="center",
            )
    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.axis("off")

# Legend
legend_patches = [
    mpatches.Patch(color=jiaf_colors[i], label=f"Phase {i}" if i > 0 else "Not affected")
    for i in range(6)
]
fig.legend(handles=legend_patches, loc="lower center", ncol=6, fontsize=10)

plt.suptitle("Cyclone Maila — Affected Areas by JIAF Severity Phase", fontsize=16)
plt.tight_layout()
plt.savefig("output/maila_severity_map.png", dpi=300, bbox_inches="tight")
plt.savefig("output/maila_severity_map.svg", bbox_inches="tight")
```

---

## 2. Administrative Boundary Data Sources

### Primary: HDX COD-AB (OCHA Common Operational Datasets)

These are the **official** humanitarian admin boundary datasets. P-coded, multi-level.

| Country | Dataset | Levels | Formats | Updated | URL |
|---|---|---|---|---|---|
| **Papua New Guinea** | COD-AB PNG | ADM0-3 (22 provinces, 87 districts, 326 LGAs) | GeoJSON, SHP, Geodatabase, XLSX | Jan 2026 | https://data.humdata.org/dataset/cod-ab-png |
| **Solomon Islands** | COD-AB SLB | ADM0-3 (9 provinces + HCC, constituencies, wards) | GeoJSON, SHP, Geodatabase, XLSX | Nov 2018 | https://data.humdata.org/dataset/cod-ab-slb |

**Download links:**
- PNG GeoJSON: `https://data.humdata.org/.../download/png_admin_boundaries.geojson.zip`
- PNG SHP: `https://data.humdata.org/.../download/png_admin_boundaries.shp.zip`
- SLB ADM1 SHP: `https://data.humdata.org/.../download/slb_admbnda_adm1.zip`
- SLB ADM2 SHP: `https://data.humdata.org/.../download/slb_admbnda_adm2.zip`

### Alternative: geoBoundaries (Open License)

| Resource | Description | URL |
|---|---|---|
| **geoBoundaries** | CC BY 4.0 global admin boundaries for every country. API-accessible. 372 stars on GitHub. | https://github.com/wmgeolab/geoBoundaries |
| **pygeoboundaries** | Python package to fetch geoBoundaries data programmatically | https://github.com/ibhalin/pygeoboundaries |
| **API** | `https://www.geoboundaries.org/api/current/gbOpen/PNG/ADM1/` | Direct GeoJSON download |

```python
# Example: fetch boundaries via geoBoundaries API
import requests, geopandas as gpd

url = "https://www.geoboundaries.org/api/current/gbOpen/PNG/ADM1/"
meta = requests.get(url).json()
gdf = gpd.read_file(meta["gjDownloadURL"])
```

### Natural Earth (Backup)

| Resource | Description | URL |
|---|---|---|
| **Natural Earth** | 1:10m admin boundaries, good for regional context maps | https://www.naturalearthdata.com/downloads/ |

---

## 3. Alternative / Complementary Mapping Tools

### A. Folium (Interactive Web Maps)

| Aspect | Detail |
|---|---|
| **What** | Python library for Leaflet.js maps — interactive, zoomable, tile-based |
| **Best for** | Web-based dashboards, interactive exploration |
| **Limitation** | Produces HTML files, not static images for Word/PDF insertion |
| **Install** | `pip install folium` |
| **Use case** | Could generate an interactive companion map alongside static report maps |

```python
import folium
m = folium.Map(location=[-6.5, 155], zoom_start=6)
folium.GeoJson(png_adm1, style_function=lambda f: {
    "fillColor": jiaf_colors.get(severity.get(f["properties"]["ADM1_EN"], 0)),
    "fillOpacity": 0.7,
}).add_to(m)
m.save("output/maila_interactive_map.html")
```

### B. Plotly Express (Interactive + Static Export)

| Aspect | Detail |
|---|---|
| **What** | High-level plotting library with choropleth_mapbox |
| **Best for** | Quick interactive maps with static export via `write_image()` |
| **Install** | `pip install plotly kaleido` |

### C. QGIS (Desktop GIS)

| Aspect | Detail |
|---|---|
| **What** | Full-featured open-source desktop GIS application |
| **Best for** | Complex cartography, print layouts, atlas generation |
| **Limitation** | Manual/GUI-based (not scriptable for automated pipeline, though Python plugin exists) |
| **Cost** | Free, open source |
| **URL** | https://qgis.org |

### D. MapAction Toolbox (Humanitarian-Specific)

| Aspect | Detail |
|---|---|
| **What** | NGO that produces standardised humanitarian maps during emergencies |
| **GitHub** | https://github.com/mapaction (95 repos) |
| **Key repos** | `flood-mapping-tool` (Streamlit + Google Earth Engine, 26 stars), `hazard-processing-tool` (GeoPandas + Rasterio + S3, processes cyclone/flood/earthquake hazard data), `disaster-impact` (Jupyter-based multi-source disaster data ETL) |
| **OCHA icons** | `ocha-humanitarian-icons-for-gis` — official humanitarian map symbology (21 stars) |
| **Relevance** | Professional humanitarian cartography standards; useful for map styling conventions |

### E. OCHA CHD (Centre for Humanitarian Data)

| Aspect | Detail |
|---|---|
| **What** | UN OCHA's data team — 487 repos on GitHub |
| **GitHub** | https://github.com/OCHA-DAP |
| **Key repos** | `hdx-python-api` (90 stars — programmatic access to HDX datasets), `hdx-python-country` (26 stars — country/region code mapping), `pa-anticipatory-action` (17 stars — anticipatory action analytics), `hdx-signals` (12 stars — automated alerts) |
| **Relevance** | Source of official COD-AB boundary data; API for automated data retrieval |

---

## 4. Map Types for the SA Report

### Map 1: Regional Overview (Both Countries)
- **Extent**: Solomon Sea region showing PNG eastern provinces + western Solomon Islands
- **Content**: All affected provinces colour-coded by JIAF severity, cyclone track overlay
- **Purpose**: Executive summary visual — "where is the crisis and how severe"
- **Data**: ADM1 boundaries + severity scores + cyclone track coordinates

### Map 2: Papua New Guinea Detail
- **Extent**: PNG eastern provinces (East New Britain, Bougainville, Milne Bay + secondary provinces)
- **Content**: ADM1 coloured by severity, ADM2 boundaries shown as thin lines, key locations labelled (Kokopo, Buka, Alotau, Rabaul)
- **Purpose**: PNG-specific damage overview

### Map 3: Solomon Islands Detail
- **Extent**: Western and Choiseul provinces + Isabel + Guadalcanal
- **Content**: ADM1/ADM2 coloured by severity, key islands and towns labelled (Gizo, Simbo, Taro Island, Buala)
- **Purpose**: SI-specific damage overview

### Map 4: Bougainville Hotspot (Optional)
- **Extent**: Bougainville at ADM2 level (North, Central, South districts)
- **Content**: District-level severity, landslide locations marked, key infrastructure (Buka, Arawa, Buin, destroyed bridge)
- **Purpose**: Detailed view of hardest-hit area

---

## 5. Implementation Plan

### Phase 1: Setup & Data (Day 1)
1. Install dependencies: `pip install geopandas matplotlib contextily mapclassify`
2. Download COD-AB shapefiles from HDX for PNG and Solomon Islands
3. Verify shapefiles load correctly, check province name fields
4. Create severity data CSV mapping province names to JIAF phases

### Phase 2: Base Maps (Day 1-2)
1. Script to generate Map 1 (regional overview) — both countries
2. Script to generate Map 2 (PNG detail)
3. Script to generate Map 3 (SI detail)
4. Standardise styling: JIAF colour palette, consistent fonts, legends

### Phase 3: Enhancement (Day 2-3)
1. Add basemap tiles (contextily) for geographic reference
2. Add cyclone track line overlay (from BoM/JTWC track data)
3. Add point markers for key events (landslide sites, damaged infrastructure)
4. Add scale bar and north arrow
5. Export at print-quality DPI (300+)

### Phase 4: Integration
1. Add maps to the SA template as referenced figures
2. Create a reusable mapping script that can be adapted for future events

---

## 6. Colour Palette — Intersectoral Severity Scale

Standard humanitarian severity colour coding:

| Phase | Label | Hex Colour | RGB |
|---|---|---|---|
| Not affected | — | `#E0E0E0` | (224, 224, 224) |
| Phase 1 | Minimal impact / adequate conditions | `#FFF9C4` | (255, 249, 196) |
| Phase 2 | Low impact | `#FFE082` | (255, 224, 130) |
| Phase 3 | Moderate impact | `#FFB74D` | (255, 183, 77) |
| Phase 4 | High impact | `#FF8A65` | (255, 138, 101) |
| Phase 5 | Extreme impact / critical conditions | `#E65100` | (230, 81, 0) |

> These colours use a yellow-to-orange gradient for the severity scale.

---

## 7. Key GitHub Repos Summary

| Repo | Stars | Description | Relevance |
|---|---|---|---|
| **wmgeolab/geoBoundaries** | 372 | Global admin boundaries database (CC BY 4.0) | Boundary data source; Python API available |
| **OCHA-DAP/hdx-python-api** | 90 | Python API for HDX data portal | Programmatic access to COD-AB shapefiles |
| **mapaction/flood-mapping-tool** | 26 | Streamlit + Google Earth Engine flood extent mapping | Reference for humanitarian mapping UI patterns |
| **mapaction/ocha-humanitarian-icons-for-gis** | 21 | OCHA humanitarian map icons for ArcGIS/QGIS | Map symbology standards |
| **OCHA-DAP/pa-anticipatory-action** | 17 | Anticipatory action analytics with maps | Reference for OCHA-standard severity mapping |
| **OCHA-DAP/hdx-python-country** | 26 | Country/region code utilities | P-code matching for boundary data |
| **mapaction/hazard-processing-tool** | 0 | GeoPandas + Rasterio hazard processing (cyclone, flood) | Direct pattern for our use case |
| **mapaction/disaster-impact** | 0 | Multi-source disaster data ETL (GDACS, GLIDE, EM-DAT) | Data acquisition patterns |
| **ibhalin/pygeoboundaries** | — | Python package for geoBoundaries API | Simplest boundary data download |
| **m-bilal-ahmed/RescueMap-AI** | — | FOSS4G 2025 disaster response geospatial platform | Real-time validation patterns |

---

## 8. Recommendation

**For our use case (simple severity maps for a Word/PDF report), the recommended stack is:**

```
GeoPandas + Matplotlib + COD-AB shapefiles from HDX
```

**Why:**
- No API keys or cloud accounts needed
- Produces publication-quality static PNG/SVG images
- Shapefiles are official OCHA humanitarian data (COD-AB)
- Fully scriptable — one Python script can generate all maps
- Reproducible for future cyclone events (just update severity data + boundaries)
- GeoPandas is the de-facto standard for geospatial Python work
- MapAction and OCHA CHD both use GeoPandas in their tools

**Next step:** Download the COD-AB shapefiles and build the mapping script.
