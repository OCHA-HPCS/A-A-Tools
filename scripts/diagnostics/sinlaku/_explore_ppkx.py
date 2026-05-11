"""Extract and explore the ArcGIS ppkx package without ArcGIS Pro."""
import py7zr
import os

ppkx = "data/undac_extract/02-data/MA000_Chuuk_All_Data.ppkx"
outdir = "data/undac_extract/ppkx_extract"
os.makedirs(outdir, exist_ok=True)

with py7zr.SevenZipFile(ppkx, mode="r") as z:
    names = z.getnames()
    print(f"Total files in ppkx: {len(names)}")

    dirs = set()
    exts = {}
    for n in names:
        parts = n.split("/")
        if len(parts) > 1:
            dirs.add(parts[0])
        ext = os.path.splitext(n)[1].lower()
        exts[ext] = exts.get(ext, 0) + 1

    print("\nTop-level dirs:")
    for d in sorted(dirs):
        count = sum(1 for n in names if n.startswith(d + "/"))
        print(f"  {d}/ ({count} files)")

    print("\nFile types:")
    for ext, count in sorted(exts.items(), key=lambda x: -x[1])[:15]:
        label = ext if ext else "(no ext)"
        print(f"  {label}: {count}")

    # Look for directly usable formats
    useful_exts = [".shp", ".geojson", ".json", ".csv", ".xlsx", ".gpkg", ".kml", ".kmz"]
    useful = [n for n in names if any(n.lower().endswith(e) for e in useful_exts)]
    if useful:
        print(f"\nDirectly usable files:")
        for u in useful:
            print(f"  {u}")

    # Look for geodatabase
    gdb_files = [n for n in names if ".gdb" in n.lower()]
    if gdb_files:
        gdb_names = set()
        for g in gdb_files:
            for part in g.split("/"):
                if ".gdb" in part.lower():
                    gdb_names.add(part)
        print(f"\nGeodatabases found: {gdb_names}")
        print(f"  Total gdb files: {len(gdb_files)}")

    # Extract everything
    print(f"\nExtracting to {outdir}...")
    z.extractall(path=outdir)
    print("Extraction complete!")
