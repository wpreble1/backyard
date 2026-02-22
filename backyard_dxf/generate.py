"""
Generate a DXF layout of the Dupre St backyard for viewing in LibreCAD.

Usage:
    python backyard_dxf/generate.py

Workflow:
    1. Edit measurements / add objects below
    2. Run this script
    3. Open or reload dupre_backyard.dxf in LibreCAD
"""

from pathlib import Path

import ezdxf
from ezdxf import zoom
from ezdxf.enums import TextEntityAlignment

OUTPUT_DIR = Path(__file__).parent
OUTPUT_FILE = OUTPUT_DIR / "dupre_backyard.dxf"

# All coordinates in inches, origin at SW corner of the lot.
# Measurements pulled from scenes/dupre_st_backyard.yaml as a starting point.

# ---------------------------------------------------------------------------
# Layer colors (AutoCAD Color Index)
#   1=red, 2=yellow, 3=green, 4=cyan, 5=blue, 6=magenta, 7=white/black
# ---------------------------------------------------------------------------
LAYERS = {
    "fences":     {"color": 3},   # green
    "structures": {"color": 5},   # blue
    "deck":       {"color": 6},   # magenta
    "trees":      {"color": 2},   # yellow
    "furniture":  {"color": 1},   # red
    "labels":     {"color": 7},   # white/black (default)
}

LABEL_HEIGHT = 14  # text height in inches (drawing units)

# ---------------------------------------------------------------------------
# Fences  (polylines, not closed)
# ---------------------------------------------------------------------------
FENCES = [
    {"name": "west_fence",  "points": [(132, 0), (132, 604)]},
    {"name": "north_fence", "points": [(0, 604), (556, 604)]},
    {"name": "east_fence",  "points": [(456, 0), (456, 604)]},
]

# ---------------------------------------------------------------------------
# Structures  (closed rectangular footprints)
# ---------------------------------------------------------------------------
STRUCTURES = [
    {
        "name": "neighbor_house",
        "footprint": [(0, 0), (100, 0), (100, 100), (0, 100)],
    },
    {
        "name": "house",
        "footprint": [(168, 0), (442, 0), (442, 146), (168, 146)],
    },
    {
        "name": "troy_shed",
        "footprint": [(480, 422), (560, 422), (560, 604), (480, 604)],
    },
]

# ---------------------------------------------------------------------------
# Deck
# ---------------------------------------------------------------------------
DECK = {
    "name": "deck",
    "footprint": [(252, 146), (442, 146), (442, 266), (252, 266)],
}

# ---------------------------------------------------------------------------
# Trees  (circle with center + radius)
# ---------------------------------------------------------------------------
TREES = [
    {"name": "orange_tree", "center": (347, 323), "radius": 72},
]

# ---------------------------------------------------------------------------
# Block definitions  (geometry centered at origin, placed via insert point)
#
# Each block is a reusable group. In LibreCAD you can grab and drag the
# INSERT as a single piece. To read back positions after manual edits,
# an LLM can parse the INSERT entities from the DXF.
# ---------------------------------------------------------------------------
BLOCK_DEFS = {
    "outdoor_table": {
        "layer": "furniture",
        "entities": [
            # table top -- 42" diameter circle
            {"type": "circle", "center": (0, 0), "radius": 21},
            # overall footprint -- 96" diameter (table + chairs reach)
            {"type": "circle", "center": (0, 0), "radius": 48},
            # 4 chairs, ~24x24", placed around the table
            {"type": "rect", "corners": [(13, -12), (37, -12), (37, 12), (13, 12)]},
            {"type": "rect", "corners": [(-12, 15), (12, 15), (12, 39), (-12, 39)]},
            {"type": "rect", "corners": [(-12, -41), (12, -41), (12, -17), (-12, -17)]},
            {"type": "rect", "corners": [(-38, -10), (-14, -10), (-14, 14), (-38, 14)]},
        ],
    },
}

# Block placements -- insert_point is where the block origin lands in the yard.
# After moving things in LibreCAD, update these coordinates to match.
BLOCK_INSERTS = [
    {"block": "outdoor_table", "insert_point": (273, 378)},
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def centroid(pts: list[tuple[float, float]]) -> tuple[float, float]:
    """Average of a list of 2D points."""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def midpoint_of_polyline(pts: list[tuple[float, float]]) -> tuple[float, float]:
    """Midpoint of the bounding box of a polyline."""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def add_label(msp, text: str, position: tuple[float, float], layer: str = "labels"):
    msp.add_text(
        text,
        height=LABEL_HEIGHT,
        dxfattribs={"layer": layer},
    ).set_placement(position, align=TextEntityAlignment.MIDDLE_CENTER)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def generate():
    doc = ezdxf.new("R2010")  # pyright: ignore[reportPrivateImportUsage]
    msp = doc.modelspace()

    for name, props in LAYERS.items():
        doc.layers.add(name, color=props["color"])

    # --- Fences ---
    for fence in FENCES:
        pts = fence["points"]
        for i in range(len(pts) - 1):
            msp.add_line(pts[i], pts[i + 1], dxfattribs={"layer": "fences"})
        label_pos = midpoint_of_polyline(pts)
        add_label(msp, fence["name"], label_pos)

    # --- Structures ---
    for struct in STRUCTURES:
        fp = struct["footprint"]
        msp.add_lwpolyline(fp, close=True, dxfattribs={"layer": "structures"})
        add_label(msp, struct["name"], centroid(fp))

    # --- Deck ---
    fp = DECK["footprint"]
    msp.add_lwpolyline(fp, close=True, dxfattribs={"layer": "deck"})
    add_label(msp, DECK["name"], centroid(fp))

    # --- Trees ---
    for tree in TREES:
        msp.add_circle(tree["center"], tree["radius"], dxfattribs={"layer": "trees"})
        add_label(msp, tree["name"], tree["center"])

    # --- Block definitions ---
    for block_name, block_def in BLOCK_DEFS.items():
        block = doc.blocks.new(name=block_name)
        layer = block_def["layer"]
        for ent in block_def["entities"]:
            if ent["type"] == "circle":
                block.add_circle(ent["center"], ent["radius"], dxfattribs={"layer": layer})
            elif ent["type"] == "rect":
                block.add_lwpolyline(ent["corners"], close=True, dxfattribs={"layer": layer})

    # --- Block inserts ---
    for ins in BLOCK_INSERTS:
        msp.add_blockref(ins["block"], ins["insert_point"], dxfattribs={"layer": "furniture"})
        add_label(msp, ins["block"], ins["insert_point"])

    zoom.extents(msp)
    doc.saveas(OUTPUT_FILE)
    print(f"Wrote {OUTPUT_FILE}")


if __name__ == "__main__":
    generate()
