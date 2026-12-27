"""Writes public/shapes.json, the outlines the page draws: every county and state, projected and laid out exactly
as the Lisp interpreter's plot-county-map draws the whole country (Alaska, Hawaii and Puerto Rico inset), as SVG
paths. County boundaries change rarely; run this again when they do, and deploy:

    python3 build_shapes.py
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lisp_interp"))

import matplotlib.path
import numpy as np

from lisp_core import Keyword
import lisp_maps

MAP_WIDTH = 1000                    # the width of the drawing, in SVG units
MARGIN_SHARE = 0.02                 # of the map's larger side, left empty around it (as plot-county-map does)
RESOLUTION = "20m"
WHO = "build_shapes"


def shapes_of(level, year=None):
    """({code: shape}, {code: name}, {code: square meters of land}) of the counties or states."""
    options = [Keyword(":resolution"), RESOLUTION] + ([] if year is None else [Keyword(":year"), year])
    table = lisp_maps.census_shapes(level, *options)
    shapes, codes = lisp_maps.shapes_and_codes(table, WHO, level)
    columns = lisp_maps.table_columns(table, WHO)

    def column(name):
        return lisp_maps.column_values(lisp_maps.find_column(columns, name, WHO))

    names = dict(zip(codes, (str(name) for name in column("NAME"))))
    areas = dict(zip(codes, (float(area) for area in column("ALAND"))))
    return dict(zip(codes, shapes)), names, areas


def main():
    states, state_names, _ = shapes_of("state")
    project = lisp_maps.map_projection(list(states.values()))
    state_rings = {code: project(shape) for code, shape in states.items()}
    state_rings = {code: rings for code, rings in state_rings.items() if rings}

    every_point = np.vstack([ring for rings in state_rings.values() for ring in rings])
    (left, bottom), (right, top) = every_point.min(axis=0), every_point.max(axis=0)
    margin = MARGIN_SHARE * max(right - left, top - bottom)
    left, bottom, right, top = left - margin, bottom - margin, right + margin, top + margin
    scale = MAP_WIDTH / (right - left)

    def svg_path(rings):
        parts = []
        for ring in rings:
            points = ["%.1f,%.1f" % ((x - left) * scale, (top - y) * scale) for x, y in ring]
            parts.append("M" + "L".join(points) + "Z")
        return "".join(parts)

    def counties(year):
        shapes, names, areas = shapes_of("county", year)
        found, on_map = {}, {}
        for code, shape in shapes.items():
            rings = project(shape) if code[:2] in state_rings else None
            if rings:
                found[code] = {"d": svg_path(rings), "name": "%s, %s" % (names[code], state_names[code[:2]]),
                               "area": areas[code]}
                on_map[code] = rings
        return found, on_map

    current, current_rings = counties(None)
    centers = {code: lisp_maps.center_of(rings) for code, rings in current_rings.items()}
    retired = {}                    # counties that have since been replaced, such as Connecticut's
    for year in lisp_maps.RETIRED_COUNTIES_YEARS:
        found, rings = counties(year)
        for code, county in found.items():
            if code not in current and code not in retired:
                # today's counties of the same ground: those whose center is inside this one
                outlines = [matplotlib.path.Path(ring, closed=True) for ring in rings[code]]
                county["covers"] = [today for today, center in centers.items() if today[:2] == code[:2]
                                    and any(outline.contains_point(center) for outline in outlines)]
                retired[code] = county

    result = {"width": MAP_WIDTH, "height": round((top - bottom) * scale, 1), "counties": current,
              "retired": retired, "states": [svg_path(rings) for rings in state_rings.values()]}
    with open(os.path.join(HERE, "public", "shapes.json"), "w") as f:
        json.dump(result, f, separators=(",", ":"))
    print("%d counties, %d retired counties, %d states" % (len(current), len(retired), len(state_rings)))


if __name__ == "__main__":
    main()
