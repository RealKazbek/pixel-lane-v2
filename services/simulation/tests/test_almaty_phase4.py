"""Automated tests for Phase 4 Almaty OSM networks and WGS84 GeoJSON export."""

import json
from pathlib import Path

from adapters.geometry_adapter import extract_network_geometries
from geojson_export import export_network_geojson
from osm_import import validate_network_quality

NET_DIR = Path(__file__).resolve().parents[1] / "networks"


def test_almaty_networks_quality_and_tls_counts():
    q_single = validate_network_quality(NET_DIR / "almaty_single.net.xml")
    assert q_single["tls_count"] == 1

    q_corr = validate_network_quality(NET_DIR / "almaty_corridor.net.xml")
    assert q_corr["tls_count"] == 4

    q_dist = validate_network_quality(NET_DIR / "almaty_district.net.xml")
    assert q_dist["tls_count"] == 25


def test_almaty_geometry_extraction():
    geoms = extract_network_geometries(NET_DIR / "almaty_corridor.net.xml")
    assert len(geoms) == 4


def test_geojson_export_wgs84(tmp_path: Path):
    res = export_network_geojson(NET_DIR / "almaty_single.net.xml", tmp_path)
    roads = json.loads(res["roads"].read_text(encoding="utf-8"))
    tls = json.loads(res["tls"].read_text(encoding="utf-8"))
    assert len(roads["features"]) > 0
    assert len(tls["features"]) == 1
    lon, lat = tls["features"][0]["geometry"]["coordinates"]
    assert 76.9 < lon < 77.0
    assert 43.2 < lat < 43.3
