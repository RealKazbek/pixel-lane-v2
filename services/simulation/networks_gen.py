"""Reproducible SUMO network generators: corridor (3 TLS) and 3x3 urban grid (9 TLS)."""

from __future__ import annotations

import subprocess
from pathlib import Path

NETWORKS_DIR = Path(__file__).resolve().parent / "networks"


def _run_netconvert(nod_xml: Path, edg_xml: Path, out_net: Path) -> None:
    cmd = [
        "netconvert",
        f"--node-files={nod_xml}",
        f"--edge-files={edg_xml}",
        f"--output-file={out_net}",
        "--no-turnarounds=true",
        "--tls.guess=true",
        "--tls.default-type=static",
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)


def generate_corridor(out_dir: Path = NETWORKS_DIR) -> Path:
    """Generate a 3-intersection corridor with heterogeneous link lengths (200m, 350m)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    nod = out_dir / "corridor.nod.xml"
    edg = out_dir / "corridor.edg.xml"
    net = out_dir / "corridor.net.xml"

    nod.write_text(
        """<nodes>
  <node id="W_ext" x="-250" y="0" type="priority"/>
  <node id="J1" x="0" y="0" type="traffic_light"/>
  <node id="J2" x="200" y="0" type="traffic_light"/>
  <node id="J3" x="550" y="0" type="traffic_light"/>
  <node id="E_ext" x="800" y="0" type="priority"/>
  <node id="J1_N" x="0" y="200" type="priority"/>
  <node id="J1_S" x="0" y="-200" type="priority"/>
  <node id="J2_N" x="200" y="200" type="priority"/>
  <node id="J2_S" x="200" y="-200" type="priority"/>
  <node id="J3_N" x="550" y="200" type="priority"/>
  <node id="J3_S" x="550" y="-200" type="priority"/>
</nodes>
""",
        encoding="utf-8",
    )

    edges = [
        ("W_ext", "J1", 2), ("J1", "W_ext", 2),
        ("J1", "J2", 2), ("J2", "J1", 2),
        ("J2", "J3", 2), ("J3", "J2", 2),
        ("J3", "E_ext", 2), ("E_ext", "J3", 2),
        ("J1_N", "J1", 2), ("J1", "J1_N", 2),
        ("J1_S", "J1", 2), ("J1", "J1_S", 2),
        ("J2_N", "J2", 1), ("J2", "J2_N", 1),
        ("J2_S", "J2", 1), ("J2", "J2_S", 1),
        ("J3_N", "J3", 2), ("J3", "J3_N", 2),
        ("J3_S", "J3", 2), ("J3", "J3_S", 2),
    ]
    edg_lines = ["<edges>"]
    for u, v, lanes in edges:
        edg_lines.append(f'  <edge id="{u}_to_{v}" from="{u}" to="{v}" numLanes="{lanes}" speed="13.89"/>')
    edg_lines.append("</edges>\n")
    edg.write_text("\n".join(edg_lines), encoding="utf-8")

    _run_netconvert(nod, edg, net)
    return net


def generate_grid3x3(out_dir: Path = NETWORKS_DIR, spacing: float = 250.0) -> Path:
    """Generate a 3x3 urban grid with 9 signalized intersections."""
    out_dir.mkdir(parents=True, exist_ok=True)
    nod = out_dir / "grid3x3.nod.xml"
    edg = out_dir / "grid3x3.edg.xml"
    net = out_dir / "grid3x3.net.xml"

    nodes = ["<nodes>"]
    for r in range(3):
        for c in range(3):
            nodes.append(f'  <node id="J{r}{c}" x="{c * spacing}" y="{r * spacing}" type="traffic_light"/>')
    # Boundary nodes
    for r in range(3):
        nodes.append(f'  <node id="W{r}" x="{-spacing}" y="{r * spacing}" type="priority"/>')
        nodes.append(f'  <node id="E{r}" x="{3 * spacing}" y="{r * spacing}" type="priority"/>')
    for c in range(3):
        nodes.append(f'  <node id="S{c}" x="{c * spacing}" y="{-spacing}" type="priority"/>')
        nodes.append(f'  <node id="N{c}" x="{c * spacing}" y="{3 * spacing}" type="priority"/>')
    nodes.append("</nodes>\n")
    nod.write_text("\n".join(nodes), encoding="utf-8")

    edges = ["<edges>"]
    def add_pair(u: str, v: str, lanes: int = 2) -> None:
        edges.append(f'  <edge id="{u}_to_{v}" from="{u}" to="{v}" numLanes="{lanes}" speed="13.89"/>')
        edges.append(f'  <edge id="{v}_to_{u}" from="{v}" to="{u}" numLanes="{lanes}" speed="13.89"/>')

    for r in range(3):
        add_pair(f"W{r}", f"J{r}0", 2)
        add_pair(f"J{r}0", f"J{r}1", 2)
        add_pair(f"J{r}1", f"J{r}2", 2)
        add_pair(f"J{r}2", f"E{r}", 2)
    for c in range(3):
        add_pair(f"S{c}", f"J0{c}", 2)
        add_pair(f"J0{c}", f"J1{c}", 2)
        add_pair(f"J1{c}", f"J2{c}", 2)
        add_pair(f"J2{c}", f"N{c}", 2)
    edges.append("</edges>\n")
    edg.write_text("\n".join(edges), encoding="utf-8")

    _run_netconvert(nod, edg, net)
    return net


if __name__ == "__main__":
    print("Corridor:", generate_corridor())
    print("Grid3x3:", generate_grid3x3())
