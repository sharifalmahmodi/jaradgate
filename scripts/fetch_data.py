"""Fetch the FAO desert-locust observations 2020 CSVs (CC BY 4.0).

Source dataset: https://data.apps.fao.org/catalog/dataset/088f29ea-6e33-4e9c-8779-9b64dd2450b0
Four resources (swarms/bands/hoppers/adults), presence-only field
observations.  Raw CSVs are not bundled in this repo; this script
downloads them into a work directory for scripts/train.py.

Usage: python3 scripts/fetch_data.py --workdir ../jaradgate-work
"""
import argparse
import os
import urllib.request

BASE = ("https://data.apps.fao.org/catalog/dataset/"
        "088f29ea-6e33-4e9c-8779-9b64dd2450b0/resource/{rid}/download/{name}.csv")
RESOURCES = {
    "swarms_2020": "c6f2d161-89e4-4ce3-9ef2-252a9094ed13",
    "bands_2020": "e4074d13-b438-46b5-ba17-824bc7ab500b",
    "hoppers_2020": "ca4a9750-984f-4e12-b8e7-b6222a05e747",
    "adults_2020": "d9843236-6f85-4f58-a8a5-bde3d2c4fd24",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", required=True)
    args = ap.parse_args()
    out_dir = os.path.join(args.workdir, "data")
    os.makedirs(out_dir, exist_ok=True)
    for name, rid in RESOURCES.items():
        url = BASE.format(rid=rid, name=name)
        dest = os.path.join(out_dir, name + ".csv")
        urllib.request.urlretrieve(url, dest)
        print(f"{name}.csv -> {dest} ({os.path.getsize(dest)} bytes)")
    print("FAO desert-locust observations 2020, CC BY 4.0. "
          "Presence-only: absence of reports is not absence of locusts.")


if __name__ == "__main__":
    main()
