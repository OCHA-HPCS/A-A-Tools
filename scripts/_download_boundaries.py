"""Download COD-AB boundaries for JAM, PHL, VNM from HDX."""
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

BOUNDARIES = {
    "jam": {
        "url": "https://data.humdata.org/dataset/fee5299d-52f5-4273-a878-56175210da82/resource/22340d86-48a3-4dbb-bec9-772d0187e25d/download/jam_admin_boundaries.shp.zip",
    },
    "phl": {
        "url": "https://data.humdata.org/dataset/caf116df-f984-4deb-85ca-41b349d3f313/resource/12457689-6a86-4474-8032-5ca9464d38a8/download/phl_adm_psa_namria_20231106_shp.zip",
    },
    "vnm": {
        "url": "https://data.humdata.org/dataset/3cb544a9-9d04-4f54-94e2-93230efd8ceb/resource/cb274bdf-f332-48bd-bfcc-d6fe3a5e4334/download/vnm_admin_boundaries.shp.zip",
    },
}


def download_boundary(iso3: str, info: dict) -> bool:
    dest_dir = ROOT / "data" / "boundaries" / iso3
    
    # Check if already exists
    if dest_dir.exists() and any(dest_dir.rglob("*.shp")):
        shps = list(dest_dir.rglob("*.shp"))
        print(f"  {iso3.upper()}: Already have {len(shps)} shapefiles in {dest_dir}")
        for s in shps:
            print(f"    {s.name}")
        return True
    
    dest_dir.mkdir(parents=True, exist_ok=True)
    url = info["url"]
    print(f"  {iso3.upper()}: Downloading from HDX...")
    print(f"    URL: {url[:100]}...")
    
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "A-A-Tools/1.0"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = resp.read()
        
        size_mb = len(data) / 1024 / 1024
        print(f"    Downloaded: {size_mb:.1f} MB")
        
        zip_path = dest_dir / "download.zip"
        zip_path.write_bytes(data)
        
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(dest_dir)
        
        zip_path.unlink()
        
        shps = list(dest_dir.rglob("*.shp"))
        print(f"  ✓ {iso3.upper()}: {len(shps)} shapefiles extracted")
        for s in shps:
            print(f"    {s.name}")
        return True
        
    except Exception as e:
        print(f"  ✗ {iso3.upper()}: Download failed: {e}")
        return False


def main():
    print("=" * 60)
    print("  DOWNLOADING COD-AB BOUNDARIES")
    print("=" * 60)
    
    for iso3, info in BOUNDARIES.items():
        print()
        download_boundary(iso3, info)
    
    print(f"\n{'=' * 60}")
    print("  DONE")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
