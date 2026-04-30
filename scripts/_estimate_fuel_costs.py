"""
Estimate fuel quantity and cost for boat travel from state ports to each island.

Models three vessel types commonly used in Pacific island humanitarian logistics:

1. Small speedboat (25-30ft panga/banana boat)
   - Outboard 150hp, crew 2-4 + light cargo
   - Burn rate: ~10-12 gal/hr diesel/gasoline
   - Cruise speed: ~20 knots (23 mph)
   - Consumption: ~0.5 gal/statute mile
   - Range: ~150-200 miles (limited by fuel capacity ~60-100 gal)
   - Use: rapid assessment, light supply runs, <200mi trips

2. Medium cargo/workboat (40-65ft landing craft or fishing vessel)
   - Twin diesel ~300-400hp total
   - Burn rate: ~15-25 gal/hr
   - Cruise speed: ~10 knots (11.5 mph)
   - Consumption: ~1.8 gal/statute mile
   - Range: 300-600 miles (fuel capacity ~500-1000 gal)
   - Use: cargo delivery, evacuation, medium-distance supply

3. Large inter-island vessel (100-160ft, e.g. Caroline Voyager, Micro Glory)
   - Main engine 500-1200hp
   - Burn rate: ~40-80 gal/hr
   - Cruise speed: ~10-12 knots (11.5-13.8 mph)
   - Consumption: ~5.5 gal/statute mile
   - Range: 500-1500+ miles
   - Use: bulk cargo, passenger ferry, major supply operations

Fuel price sources:
- Numbeo 2026: FSM gasoline ~$2.01/L = ~$7.61/gal
- Pacific island diesel typically $5.50-$7.50/gal at port
- Estimate: $6.50/gal marine diesel at state port (2026)
- Note: Actual prices vary by state and availability

References:
- SPC Pacific Maritime Transport Reports
- USCG Pacific island vessel surveys
- FSM Dept of Transportation inter-island shipping data
- ADB Pacific Shipping Studies
"""
import pandas as pd
import csv

# ============================================================
# FUEL PRICE ASSUMPTIONS (USD per US gallon)
# ============================================================
DIESEL_PRICE_PER_GAL = 6.50  # Marine diesel at state port, 2026 estimate
# Note: Can vary $5.50-$8.00 across FSM states

# ============================================================
# VESSEL PROFILES
# ============================================================
VESSELS = {
    "small_speedboat": {
        "label": "Small Speedboat (25-30ft)",
        "gal_per_mi": 0.50,       # gallons per statute mile
        "speed_mph": 23.0,         # cruise speed in mph (~20 knots)
        "max_range_mi": 200,       # practical max one-way range
        "capacity_pax": 6,         # passenger capacity
        "capacity_cargo_kg": 500,  # cargo in kg
        "notes": "Outboard 150hp, limited range, fast response"
    },
    "medium_workboat": {
        "label": "Medium Workboat (40-65ft)",
        "gal_per_mi": 1.80,       # gallons per statute mile
        "speed_mph": 11.5,         # cruise speed (~10 knots)
        "max_range_mi": 600,       # practical max one-way range
        "capacity_pax": 20,
        "capacity_cargo_kg": 10000,
        "notes": "Twin diesel, cargo/pax, workhorse vessel"
    },
    "large_interisland": {
        "label": "Large Inter-Island Vessel (100-160ft)",
        "gal_per_mi": 5.50,       # gallons per statute mile
        "speed_mph": 13.0,         # cruise speed (~11 knots)
        "max_range_mi": 1500,      # practical max one-way range
        "capacity_pax": 100,
        "capacity_cargo_kg": 100000,
        "notes": "Major cargo/ferry, bulk supply operations"
    }
}

# ============================================================
# Load distance data
# ============================================================
df = pd.read_csv("data/baseline/fsm_island_port_distances.csv")

rows = []
for _, island in df.iterrows():
    dist_mi = island["dist_state_port_mi"]
    
    for vkey, v in VESSELS.items():
        fuel_gal_oneway = round(dist_mi * v["gal_per_mi"], 1)
        fuel_gal_roundtrip = round(fuel_gal_oneway * 2, 1)
        fuel_cost_oneway = round(fuel_gal_oneway * DIESEL_PRICE_PER_GAL, 2)
        fuel_cost_roundtrip = round(fuel_gal_roundtrip * DIESEL_PRICE_PER_GAL, 2)
        travel_time_hrs = round(dist_mi / v["speed_mph"], 1)
        within_range = "Yes" if dist_mi <= v["max_range_mi"] else "No"
        fuel_liters_oneway = round(fuel_gal_oneway * 3.78541, 1)
        
        rows.append({
            "ADM2_PCODE": island["ADM2_PCODE"],
            "ADM2_NAME": island["ADM2_NAME"],
            "ADM1_NAME": island["ADM1_NAME"],
            "state_port": island["state_port"],
            "dist_mi": dist_mi,
            "dist_km": island["dist_state_port_km"],
            "population": island["population"],
            "vessel_type": v["label"],
            "fuel_gal_oneway": fuel_gal_oneway,
            "fuel_liters_oneway": fuel_liters_oneway,
            "fuel_gal_roundtrip": fuel_gal_roundtrip,
            "fuel_cost_oneway_usd": fuel_cost_oneway,
            "fuel_cost_roundtrip_usd": fuel_cost_roundtrip,
            "travel_time_hrs_oneway": travel_time_hrs,
            "within_vessel_range": within_range,
            "diesel_price_per_gal": DIESEL_PRICE_PER_GAL,
        })

result = pd.DataFrame(rows)
outpath = "data/baseline/fsm_fuel_cost_estimates.csv"
result.to_csv(outpath, index=False)
print(f"Wrote {len(result)} rows to {outpath}")
print(f"  ({len(df)} islands x {len(VESSELS)} vessel types)")

# ============================================================
# Also create a summary pivot: one row per island, columns per vessel
# ============================================================
summary_rows = []
for _, island in df.iterrows():
    dist_mi = island["dist_state_port_mi"]
    row = {
        "ADM2_PCODE": island["ADM2_PCODE"],
        "ADM2_NAME": island["ADM2_NAME"],
        "ADM1_NAME": island["ADM1_NAME"],
        "state_port": island["state_port"],
        "dist_mi": dist_mi,
        "dist_km": island["dist_state_port_km"],
        "population": island["population"],
    }
    for vkey, v in VESSELS.items():
        prefix = vkey.split("_")[0]  # small, medium, large
        fuel = round(dist_mi * v["gal_per_mi"], 1)
        cost = round(fuel * DIESEL_PRICE_PER_GAL, 2)
        time_h = round(dist_mi / v["speed_mph"], 1)
        reachable = "Y" if dist_mi <= v["max_range_mi"] else "N"
        row[f"{prefix}_fuel_gal"] = fuel
        row[f"{prefix}_fuel_L"] = round(fuel * 3.78541, 1)
        row[f"{prefix}_cost_usd"] = cost
        row[f"{prefix}_cost_roundtrip_usd"] = round(cost * 2, 2)
        row[f"{prefix}_time_hrs"] = time_h
        row[f"{prefix}_reachable"] = reachable
    summary_rows.append(row)

summary = pd.DataFrame(summary_rows)
summary = summary.sort_values(["ADM1_NAME", "dist_mi"], ascending=[True, False])
summary_path = "data/baseline/fsm_fuel_cost_summary.csv"
summary.to_csv(summary_path, index=False)
print(f"Wrote {len(summary)} rows to {summary_path}")

# ============================================================
# Print key findings
# ============================================================
print(f"\n{'='*100}")
print(f"FUEL COST ESTIMATES — FSM Outer Islands from State Ports")
print(f"Diesel price: ${DIESEL_PRICE_PER_GAL:.2f}/gal | Date: April 2026")
print(f"{'='*100}")

print(f"\n--- CHUUK outer islands (from Weno Port) ---")
print(f"{'Island':<14} {'Dist':>5} {'SmBoat':>8} {'SmCost':>8} {'MedBoat':>8} {'MedCost':>9} {'LgVessel':>9} {'LgCost':>10}  Pop")
print(f"{'':14} {'(mi)':>5} {'(gal)':>8} {'(USD)':>8} {'(gal)':>8} {'(USD)':>9} {'(gal)':>9} {'(USD)':>10}")
print("-" * 100)

chuuk_outer = summary[(summary["ADM1_NAME"] == "Chuuk") & (summary["dist_mi"] > 30)]
chuuk_outer = chuuk_outer.sort_values("dist_mi", ascending=False)
for _, r in chuuk_outer.iterrows():
    rng = " *" if r["small_reachable"] == "N" else ""
    print(f"{r['ADM2_NAME']:<14} {r['dist_mi']:>5.0f} {r['small_fuel_gal']:>8.0f} {r['small_cost_usd']:>8.0f} "
          f"{r['medium_fuel_gal']:>8.0f} {r['medium_cost_usd']:>9.0f} "
          f"{r['large_fuel_gal']:>9.0f} {r['large_cost_usd']:>10.0f}  {r['population']}{rng}")

print(f"\n--- YAP outer islands (from Colonia Port) ---")
print(f"{'Island':<14} {'Dist':>5} {'SmBoat':>8} {'SmCost':>8} {'MedBoat':>8} {'MedCost':>9} {'LgVessel':>9} {'LgCost':>10}  Pop")
print(f"{'':14} {'(mi)':>5} {'(gal)':>8} {'(USD)':>8} {'(gal)':>8} {'(USD)':>9} {'(gal)':>9} {'(USD)':>10}")
print("-" * 100)

yap_outer = summary[(summary["ADM1_NAME"] == "Yap") & (summary["dist_mi"] > 10)]
yap_outer = yap_outer.sort_values("dist_mi", ascending=False)
for _, r in yap_outer.iterrows():
    rng = " *" if r["small_reachable"] == "N" else ""
    print(f"{r['ADM2_NAME']:<14} {r['dist_mi']:>5.0f} {r['small_fuel_gal']:>8.0f} {r['small_cost_usd']:>8.0f} "
          f"{r['medium_fuel_gal']:>8.0f} {r['medium_cost_usd']:>9.0f} "
          f"{r['large_fuel_gal']:>9.0f} {r['large_cost_usd']:>10.0f}  {r['population']}{rng}")

print("\n * = Beyond small speedboat range (>200mi one-way)")

# Total fuel needed for a full Chuuk outer islands supply run
print(f"\n--- TOTAL FUEL: Full Chuuk outer island roundtrip supply run ---")
for vkey, v in VESSELS.items():
    prefix = vkey.split("_")[0]
    total_gal = chuuk_outer[f"{prefix}_fuel_gal"].sum() * 2  # roundtrip
    total_cost = chuuk_outer[f"{prefix}_cost_usd"].sum() * 2
    total_L = round(total_gal * 3.78541, 0)
    print(f"  {v['label']:<42} {total_gal:>8.0f} gal ({total_L:>7.0f} L)  ${total_cost:>10,.0f}")

# Per-capita fuel cost
print(f"\n--- FUEL COST PER CAPITA (medium workboat, roundtrip) ---")
outer = summary[summary["dist_mi"] > 30].copy()
outer["per_capita"] = (outer["medium_cost_usd"] * 2) / outer["population"]
outer = outer.sort_values("per_capita", ascending=False)
for _, r in outer.head(15).iterrows():
    print(f"  {r['ADM2_NAME']:<14} {r['ADM1_NAME']:<8} pop={r['population']:>5}  "
          f"${r['medium_cost_usd']*2:>8,.0f} roundtrip  ${r['per_capita']:>7.1f}/person")
