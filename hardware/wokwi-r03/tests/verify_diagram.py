"""Verify every data path, address, and head channel against the R03 source."""
import hashlib
import json
import math
import runpy
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parents[1]
before = (root / "diagram.json").read_bytes()
source = runpy.run_path(str(root / "generate_diagram.py"))
assert (root / "diagram.json").read_bytes() == before
diagram = json.loads(before)
layout = source["layout"]
parts = {part["id"]: part for part in diagram["parts"]}
links = {(a, b) for a, b, *_ in diagram["connections"]}
assert all(endpoint.split(":")[0] in parts for link in links for endpoint in link)
kinds = Counter(p["type"] for p in parts.values())
assert kinds["board-esp32-devkit-c-v4"] == 1
assert kinds["wokwi-74hc595"] == 6
assert kinds["chip-traffic-light"] == 14
assert kinds["wokwi-neopixel"] == 504
mapping = json.loads((root / "integration/net_map.json").read_bytes())
assert mapping["layout_sha"] == hashlib.sha256((root / "layout.json").read_bytes()).hexdigest()
assert len(layout["junctions"]) == 7 and len(layout["pieces"]) == 18

for branch in "ABC":
    previous = f"DATA_{branch}:2"
    addresses = 0
    for zone in sorted((p for p in layout["pieces"] if p["chain"] == branch), key=lambda p: p["order"]):
        assert zone["rgb_address_start"] == addresses
        (x1, y1), (x2, y2) = zone["xy_mm"]
        for i in range(zone["rgb_addresses"]):
            name = f"{zone['id']}_{i:02}"
            assert (previous, name + ":DIN") in links
            assert ("esp:5V", name + ":VDD") in links
            assert ("esp:GND.1", name + ":VSS") in links
            frac = (i + 0.5) / zone["rgb_addresses"]
            assert math.isclose((parts[name]["left"] + 12) / 4, x1 + frac * (x2-x1), abs_tol=.0013)
            assert math.isclose((parts[name]["top"] + 12) / 4, y1 + frac * (y2-y1), abs_tol=.0013)
            previous = name + ":DOUT"
            addresses += 1
    assert addresses == 168
for head in layout["heads"]:
    x, y = head["xy_mm"]
    part = parts[head["id"]]
    assert math.isclose((part["left"] + 12) / 4, x, abs_tol=.0013)
    assert math.isclose((part["top"] + 30) / 4, y, abs_tol=.0013)

for row in source["pinout"]:
    name, lamp = row["Головка на карте"], row["Цвет"]
    path = f"R_{name}_{lamp}"
    assert parts[path]["attrs"]["value"] == row["Резистор Ом"]
    assert (f"{row['Регистр']}:Q{int(row['Индекс бита']) % 8}", path + ":1") in links
    assert (path + ":2", name + ":" + lamp) in links
    assert ("esp:5V", name + ":COM") in links
assert sum(2 * (last-first) for zone in layout["pieces"] for first, last, _ in zone["mask_ranges"]) == 40
print("OK: exact coordinates, 3 × 168 pixels, 18 zones, 42 channels, 40 masked addresses.")
