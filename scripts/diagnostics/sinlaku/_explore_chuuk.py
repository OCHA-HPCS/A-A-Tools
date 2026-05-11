"""Explore Chuuk population data from HDX COD-PS."""
import pandas as pd

pop = pd.read_csv(r"data\boundaries\sinlaku-chuuk\fsm_population_adm2.csv")
print("adm1Name values:", pop["adm1Name"].unique())

cpop = pop[pop["adm1Name"] == "Chuuk"]
if len(cpop) == 0:
    cpop = pop[pop["adm1_Pcode"] == "FM2"]

print(f"\nChuuk Municipalities ({len(cpop)}):")
print(cpop[["adm2_Pcode", "adm2_Name", "T_TL", "M_TL", "F_TL"]].to_string(index=False))
print(f"\nChuuk Total Population (2010 Census): {cpop['T_TL'].sum()}")

# Group by region/sub-region
print("\n=== By Region ===")
for region in cpop["Region"].unique():
    rdf = cpop[cpop["Region"] == region]
    print(f"\n{region} (total: {rdf['T_TL'].sum()}):")
    for _, r in rdf.iterrows():
        print(f"  {r['adm2_Name']:20s}  pop={r['T_TL']:>6}")
