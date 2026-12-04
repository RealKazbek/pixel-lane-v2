"""Export SUMO Almaty networks to WGS84 GeoJSON for future MapLibre integration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

import sumolib


def export_network_geojson(net_path: Path, out_dir: Path) -> Dict[str, Path]:
    """Export roads, intersections, and traffic lights in WGS84 GeoJSON."""
    out_dir.mkdir(parents=True, exist_ok=True)
    net = sumolib.net.readNet(str(net_path), withPrograms=True)

    road_features: List[Dict] = []
    for edge in net.getEdges():
        if edge.isSpecial():
            continue
        shape_xy = edge.getShape()
        coords = [list(net.convertXY2LonLat(x, y)) for x, y in shape_xy]
        road_features.append({
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": coords},
            "properties": {
                "sumo_edge_id": edge.getID(),
                "name": edge.getName() or "",
                "lane_count": edge.getLaneNumber(),
                "speed_limit_mps": edge.getSpeed(),
                "length_m": round(edge.getLength(), 2),
                "from_node": edge.getFromNode().getID(),
                "to_node": edge.getToNode().getID(),
            },
        })

    tls_features: List[Dict] = []
    for tls in net.getTrafficLights():
        tid = tls.getID()
        conns = tls.getConnections()
        if not conns:
            continue
        in_lane = conns[0][0]
        x, y = in_lane.getEdge().getToNode().getCoord()
        lon, lat = net.convertXY2LonLat(x, y)
        tls_features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {
                "tls_id": tid,
                "controlled_links": len(conns),
            },
        })

    roads_path = out_dir / f"{net_path.stem}_roads.geojson"
    tls_path = out_dir / f"{net_path.stem}_tls.geojson"
    roads_path.write_text(json.dumps({"type": "FeatureCollection", "features": road_features}, indent=2), encoding="utf-8")
    tls_path.write_text(json.dumps({"type": "FeatureCollection", "features": tls_features}, indent=2), encoding="utf-8")
    return {"roads": roads_path, "tls": tls_path}


if __name__ == "__main__":
    base = Path(__file__).resolve().parent
    out = base / "data" / "geojson"
    res = export_network_geojson(base / "networks" / "almaty_district.net.xml", out)
    print({k: str(v) for k, v in res.items()})
