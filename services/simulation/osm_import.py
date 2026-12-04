"""Reproducible OSM-to-SUMO network generation and quality validation for Almaty."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Dict, Optional, Tuple

import sumolib

SIM_DIR = Path(__file__).resolve().parent
OSM_DIR = SIM_DIR / "data" / "osm"
NET_DIR = SIM_DIR / "networks"


def convert_osm_to_sumo(
    osm_path: Path,
    out_net: Path,
    geo_bbox: Optional[Tuple[float, float, float, float]] = None,
) -> Path:
    """Convert an .osm file to a SUMO .net.xml using netconvert."""
    out_net.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "netconvert",
        f"--osm-files={osm_path}",
        f"--output-file={out_net}",
        "--geometry.remove=true",
        "--ramps.guess=true",
        "--junctions.join=true",
        "--tls.guess-signals=true",
        "--tls.discard-simple=true",
        "--no-turnarounds=true",
        "--keep-edges.by-vclass=passenger",
        "--remove-edges.isolated=true",
    ]
    if geo_bbox is not None:
        w, s, e, n = geo_bbox
        cmd.append(f"--keep-edges.in-geo-boundary={w},{s},{e},{n}")
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return out_net


def validate_network_quality(net_path: Path) -> Dict:
    """Compute road, lane, junction, and TLS counts + data quality metrics."""
    net = sumolib.net.readNet(str(net_path), withPrograms=True)
    edges = [e for e in net.getEdges() if not e.isSpecial()]
    lanes = [l for e in edges for l in e.getLanes()]
    junctions = [j for j in net.getNodes() if j.getType() != "dead_end"]
    tls_list = net.getTrafficLights()

    return {
        "net_file": net_path.name,
        "edges_count": len(edges),
        "lanes_count": len(lanes),
        "junctions_count": len(junctions),
        "tls_count": len(tls_list),
        "tls_ids": [t.getID() for t in tls_list],
        "bbox_xy": list(net.getBBoxXY()),
    }


def generate_almaty_networks() -> Dict[str, Dict]:
    """Generate Almaty single, corridor, and district SUMO networks from cached OSM."""
    osm_file = OSM_DIR / "almaty_district.osm"
    configs = {
        "almaty_district": (NET_DIR / "almaty_district.net.xml", None),
        "almaty_corridor": (NET_DIR / "almaty_corridor.net.xml", (76.9420, 43.2325, 76.9555, 43.2385)),
        "almaty_single": (NET_DIR / "almaty_single.net.xml", (76.9505, 43.2325, 76.9555, 43.2360)),
    }
    report: Dict[str, Dict] = {}
    for name, (out_net, bbox) in configs.items():
        convert_osm_to_sumo(osm_file, out_net, geo_bbox=bbox)
        report[name] = validate_network_quality(out_net)
    (NET_DIR / "almaty_quality_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(generate_almaty_networks(), indent=2))
