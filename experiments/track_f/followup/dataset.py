"""Offline byte comparison only. No network access, CSV decoding, inference or redistribution."""

import argparse
import hashlib
import json
from pathlib import Path

DOI = "10.34740/KAGGLE/DSV/2161054"
SIZE = 300061411
CSV = "78f3d150f0f2ad9c5dc7ff24dd12c00d386ad530f48c1589ad24fcd88867d3ad"
ZIP = "10e49e6220fa3c8a9d22c8bab8280ffe2d5e1e3380a6a18bcfc64ea2e8b56b92"


def receipt(path=None):
    """Secondary pointers agree. Their agreement cannot authenticate a Kaggle revision."""
    observed = None
    if path is not None:
        if not path.is_file() or path.is_symlink():
            raise ValueError("expected an ordinary local file")
        with path.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        size = path.stat().st_size
        observed = {"size": size, "sha256": digest,
                    "matches_secondary_csv": size == SIZE and digest == CSV}
    return {
        "doi": DOI, "attribution": "Kirchgässner, Wallscheid and Böcker",
        "title": "Electric Motor Temperature", "target_version": 3,
        "version_link": "https://www.kaggle.com/dsv/2161054",
        "reported_license": "CC BY-SA 4.0",
        "license_catalogue": "https://github.com/jonathanwvd/awesome-industrial-datasets/"
                             "blob/master/markdown/electric_motor_temperature.md",
        "pointer": {
            "url": "https://github.com/anqiubc/Electric-Motor-Temperature-Prediction/"
                   "blob/9851d4b604dad981118b993e45e217c4543665b7/measures_v2.csv",
            "git_blob": "cb898a598e7dbf944e38079ba3f9ab26a544e630",
            "size": SIZE, "csv_sha256": CSV,
        },
        "third_party_script": {
            "url": "https://github.com/pavanyadava007/motor-temp-edge/"
                   "blob/8f57a3197515ece6c2d0ad93d3a6b64efabedf3c/scripts/fetch_data.sh",
            "git_blob": "75a70dd3de3545e1d7429eb7d28e8c2f2fd57846",
            "fixed_revision_in_download_url": False,
            "zip_sha256": ZIP, "csv_sha256": CSV,
        },
        "compared_local_file": observed, "exact_version_verified": False,
        "exact_license_verified": False, "official_bytes_verified": False,
        "raw_observations_used_for_inference": False, "redistributed": False,
        "status": "blocked",
        "reason": "Compare the exact revision, terms and official bytes independently. "
                  "A secondary match alone cannot authorize scientific use or redistribution.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("local_csv", type=Path, nargs="?")
    value = receipt(parser.parse_args().local_csv)
    print(json.dumps(value, ensure_ascii=False, indent=2))
    observed = value["compared_local_file"]
    raise SystemExit(int(observed is not None and not observed["matches_secondary_csv"]))
