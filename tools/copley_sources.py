"""Acquire pinned MassGIS shapefiles and freeze uncut projected source features."""

import argparse
import gzip
import hashlib
import json
import zipfile
from pathlib import Path
from urllib.request import urlopen

import shapefile
from pyproj import CRS, Transformer
from shapely.geometry import box, shape

BASE = "https://s3.us-east-1.amazonaws.com/download.massgis.digital.mass.gov/shapefiles"
LAYERS = {
    "structures": (
        "structures/structures_poly_35.zip",
        "structures_poly_35",
        "f5dea06b06951aeab864bc0e818596d682cd6013ee2c6b02648017398c7397d8",
    ),
    "roads": (
        "state/MASSGIS_ROADS.zip",
        "MASSGIS_ROADS",
        "6469af2ccbfc9e12d42893d06ceb66961fa29dcdc6e18fc791a9ff73d2404a82",
    ),
    "open_space": (
        "state/openspace.zip",
        "OPENSPACE_POLY",
        "4e176fa1cf78d018e9753e4a9c5ed4987834542690412ffba5c6790dd9fe53c9",
    ),
    "water": (
        "state/hydro25k.zip",
        "HYDRO25K_POLY",
        "f99aeddb9c27a774bb020b2ba4288df8929e434d066663cb22d0d3e615e86ca6",
    ),
}
ORIGIN = Transformer.from_crs(4326, 26986, always_xy=True).transform(-71.0775, 42.35)


def freeze(archives, work, destination):
    """Download missing archives. Refuse changed bytes before reading any geometry."""
    import shutil

    work.mkdir(parents=True, exist_ok=False)
    archives.mkdir(parents=True, exist_ok=True)
    destination.mkdir(parents=True, exist_ok=True)
    ox, oy = ORIGIN
    padded = box(ox - 500, oy - 450, ox + 500, oy + 450)
    for layer, (path, stem, expected) in LAYERS.items():
        archive = archives / Path(path).name
        if not archive.exists():
            with urlopen(f"{BASE}/{path}") as response, archive.open("xb") as output:
                shutil.copyfileobj(response, output)
        with archive.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != expected:
            raise ValueError(f"{archive} differs from the pinned upstream SHA-256")
        with zipfile.ZipFile(archive) as packed:
            for suffix in (".shp", ".shx", ".dbf", ".prj", ".cpg"):
                packed.extract(stem + suffix, work)
        prj = (work / (stem + ".prj")).read_text()
        if CRS.from_wkt(prj).to_epsg() != 26986:
            raise ValueError(f"unexpected CRS for {layer}")
        with shapefile.Reader(
            work / (stem + ".shp"), encoding=(work / (stem + ".cpg")).read_text().strip()
        ) as reader:
            records = []
            for feature in reader.iterShapeRecords(bbox=padded.bounds):
                geometry = feature.shape.__geo_interface__
                if shape(geometry).intersects(padded):
                    records.append(
                        {
                            "row": feature.record.oid,
                            "fields": feature.record.as_dict(),
                            "geometry": geometry,
                        }
                    )
        data = {
            "archive_sha256": expected,
            "source": f"{BASE}/{path}",
            "member": stem,
            "crs_wkt": prj,
            "query_bbox": padded.bounds,
            "features": records,
        }
        raw = json.dumps(
            data, sort_keys=True, separators=(",", ":"), default=str, allow_nan=False
        ).encode()
        target = destination / f"{layer}.json.gz"
        target.write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))
        print(layer, len(records), hashlib.sha256(target.read_bytes()).hexdigest(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path)
    parser.add_argument("work", type=Path, help="fresh scratch directory for extracted shapefiles")
    parser.add_argument("destination", type=Path)
    freeze(**vars(parser.parse_args()))
