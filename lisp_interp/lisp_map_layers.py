"""Maps of several layers, for the Lisp interpreter, whose places can be clicked and have tooltips. A layer is made from any
table with a shape column: read-shapefile's, census-shapes', world-shapes', or world-lines'.

  (map-layer table [options])            one layer: places, lines, or points, how they look, and what a click on one does
  (clickable-map layers [options])       a widget, the map, for a notebook: it calls a layer's :click and :tooltip functions
  (clickable-map-set! map layers)        draws other layers in the same widget
  (plot-map-layers layers [options])     the same map as a chart, which goes where every chart goes and can't be clicked

How a map that can be clicked is made. matplotlib draws the map, as it draws every other, and that is a plain picture (a PNG). Over
it goes an SVG picture of the places alone, in the same positions, which can't be seen until the mouse is on one of them. Each has a
name, its layer's number and its row's ("0:15"), and lisp_pictures.py brings that name back from the page when it is clicked. So a
map that can be clicked has whatever any other map can have, and looks the same.
"""

import base64
import html
import io

import numpy as np

from lisp_core import LispError, LispString, NIL, apply_proc, keyword_options, pairs_to_list, to_display_string
from lisp_tables import column_values, find_column, is_table, table_columns, table_row
from lisp_maps import (BORDER_COLOR, BORDER_WIDTH, NAME_FONT_SIZE, NO_DATA_COLOR, PLAIN_COLOR, Labels, center_of, color_by_values,
                       color_scale, draw_cities, draw_color_bar, fitted_projection, map_cities, number_or_none, outline_path,
                       overlay_projection, projected_shapes, write_names)
from lisp_pictures import CHOSEN_CLASS, picture_widget, tooltip_text, without_time
from lisp_plot_chart import SYMBOLS, formatted_number, is_number, is_off
from lisp_shapefiles import LineShape, PointShape, Shape
from lisp_widgets import _brief, _ipywidgets, callback, check_function, check_widget, is_widget, output_widget

try:
    import matplotlib
    import matplotlib.collections
    import matplotlib.colors
    import matplotlib.lines
    import matplotlib.patches
    from matplotlib import rcParams
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
except ImportError:
    matplotlib = None           # (checked before anything is drawn)

LAYER_OPTIONS = ["color", "fill", "fill-label", "colors", "log", "fill-min", "fill-max", "format", "edge-color", "edge-width",
                 "line-width", "symbol", "symbol-size", "size", "opacity", "names", "label", "click", "tooltip"]
MAP_OPTIONS = ["title", "width", "height", "legend", "cities", "area"]
WIDGET_OPTIONS = MAP_OPTIONS + ["output"]

# The colors of layers of lines or points that don't say (the layer's number picks one), dark enough to see over places
LAYER_COLORS = ["tab:blue", "tab:red", "tab:green", "tab:purple", "tab:orange", "tab:brown"]
MAP_WIDTH = 8.0                 # inches
SHORTEST_MAP, TALLEST_MAP = 3.0, 12.0       # inches, unless :height says
LINE_WIDTH = 1.0                # points
SYMBOL_SIZE = 6.0               # points: the symbols' width
LARGEST_SYMBOL_SIZE = 20.0      # points: the largest symbol's width, when :size makes them differ
KEY_SYMBOL_SIZE = 7.0           # points: a symbol in the legend
NAME_GAP = 2.0                  # points: between a symbol and its name

# The picture on the page
PIXELS_PER_INCH = 96
DOTS_PER_PIXEL = 2              # the map has more dots than the page has pixels, to be sharp on a good screen
STEPS_PER_PIXEL = 2             # the outlines over it are in half pixels: finer than that would only make the page slower
LINE_REACH = 9                  # pixels: how wide a line is to the mouse, since a thin one is hard to point at
POINT_REACH = 5                 # pixels: the least radius of a point to the mouse
PAGE_MARGIN = 6                 # pixels: around the map, its title, and its legends
# What the mouse being on a place looks like, and the last one clicked: an outline, since a tint would change the color that stands
# for the place's value. A line is instead drawn over, wide and see-through.
PLACE_CLASS = "morris-lisp-place"
PLACE_STYLE = """
.PLACE { fill: transparent; stroke: transparent; stroke-width: 2; pointer-events: all; }
.PLACE-line { fill: none; stroke-width: LINE_REACH; pointer-events: stroke; }
.PLACE[data-click] { cursor: pointer; }
.PLACE:hover, .PLACE.CHOSEN { stroke: #111111; }
.PLACE-line:hover, .PLACE-line.CHOSEN { stroke: rgba(17, 17, 17, 0.35); }
.PLACE.CHOSEN { stroke-width: 3; }
.PLACE-line.CHOSEN { stroke: rgba(255, 190, 0, 0.7); stroke-width: LINE_REACH; }
""".replace("PLACE", PLACE_CLASS).replace("CHOSEN", CHOSEN_CLASS).replace("LINE_REACH", str(LINE_REACH))


# ---------------------------------------------------------------------------
# A layer
# ---------------------------------------------------------------------------

class MapLayer:
    """A layer of a map: its table, the shape of each row, what kind they are ("places", "lines", or "points"), and the options
    it was made with."""

    def __init__(self, table, shapes, kind, options):
        self.table = table
        self.shapes = shapes
        self.kind = kind
        self.options = options

    def __str__(self):
        return "#<map layer: %d %s>" % (len(self.shapes), self.kind)

    __repr__ = __str__


def kind_of(shape):
    if isinstance(shape, PointShape):
        return "points"
    return "lines" if isinstance(shape, LineShape) else "places"


def map_layer(table, *options):
    """(map-layer table [options]) -- a layer for clickable-map or plot-map-layers: the places, lines, or points of a table with a
    shape column, such as read-shapefile's.
    How it looks: :color, a color, or a function of a row that returns one; or :fill, a column of numbers, with :colors, :log,
    :fill-min, :fill-max, :format, and :fill-label as for plot-map; :edge-color and :edge-width of places; :line-width of lines;
    :symbol, :symbol-size, and :size (a column) of points; :opacity; :names, a column to write on the map (#t for NAME);
    :label, its name in the legend.
    What the mouse does, on a clickable-map: :click, a function that is called with the row that was clicked; and :tooltip, a
    column to show when the mouse rests on a place, or a function of the row that returns the text."""
    who = "map-layer"
    options = keyword_options(options, LAYER_OPTIONS, who)
    options = {name: value for name, value in options.items() if value is not NIL}          # ('() is as if it weren't given)
    columns = table_columns(table, who)
    if "shape" not in [name for name, _ in columns]:
        raise LispError("%s: expected a table with a shape column, such as read-shapefile or census-shapes returns" % who)
    shapes = column_values(find_column(columns, "shape", who))
    for shape in shapes:
        if not isinstance(shape, Shape):
            raise LispError("%s: the shape column must hold shapes, not %s" % (who, _brief(shape)))
    kinds = {kind_of(shape) for shape in shapes}
    if len(kinds) > 1:
        raise LispError("%s: a layer is all places, all lines, or all points; this table has %s" % (who, " and ".join(sorted(kinds))))

    for name in ("fill", "size", "names", "tooltip"):                   # those that can be a column: is there one?
        if isinstance(options.get(name), str):
            find_column(columns, str(options[name]), who)
    if "click" in options:
        check_function(options["click"], "%s: :click" % who)
    if "tooltip" in options and not isinstance(options["tooltip"], str):
        check_function(options["tooltip"], "%s: :tooltip is a column's name or a function of a row:" % who)
    if "color" in options and not isinstance(options["color"], str):
        check_function(options["color"], "%s: :color is a color or a function of a row:" % who)
    if "color" in options and "fill" in options:
        raise LispError("%s: give :color (a color) or :fill (a column of numbers), not both" % who)
    if str(options.get("symbol", "circle")) not in SYMBOLS:
        raise LispError("%s: there's no symbol %s -- the symbols are %s" % (who, options["symbol"], ", ".join(SYMBOLS)))
    for name in ("edge-width", "line-width", "symbol-size", "opacity"):
        if name in options and not (is_number(options[name]) and options[name] >= 0):
            raise LispError("%s: :%s is a number, 0 or more, not %s" % (who, name, _brief(options[name])))
    if options.get("opacity", 1) > 1:
        raise LispError("%s: :opacity is from 0, which can't be seen, to 1, which is solid" % who)
    return MapLayer(table, shapes, kinds.pop() if kinds else "places", options)


def checked_color(color, who):
    """A color's name or code, or None for no color ('() or "none")."""
    if color is NIL or color is None or str(color) == "none":
        return None
    if not isinstance(color, str) or not matplotlib.colors.is_color_like(str(color)):
        raise LispError("%s: %s isn't a color: give a name (\"steelblue\") or a code (\"#b58863\")" % (who, _brief(color)))
    return str(color)


def layer_colors(layer, number, drawn, who):
    """The color of each row drawn, None for one that isn't filled in. Without :color, the first layer's places are light gray,
    those of a layer over it are outlines, so that it can be seen, and lines and points have a color of their own."""
    color = layer.options.get("color")
    if color is None:
        if layer.kind == "places":
            color = PLAIN_COLOR if number == 0 else "none"
        else:
            color = LAYER_COLORS[number % len(LAYER_COLORS)]
    if isinstance(color, str):
        return [checked_color(color, who)] * len(drawn)
    return [checked_color(apply_proc(color, [table_row(layer.table, row)]), who) for row in drawn]


def symbol_sizes(layer, drawn, who):
    """The width, in points, of each point's symbol. With :size, a column, a symbol's area is in proportion to its value, and one
    with no value, or a value of 0 or less, isn't drawn (its size is 0)."""
    column = layer.options.get("size")
    if column is None:
        return [float(layer.options.get("symbol-size", SYMBOL_SIZE))] * len(drawn)
    values = column_values(find_column(table_columns(layer.table, who), str(column), who))
    values = [max(number_or_none(values[row]) or 0.0, 0.0) for row in drawn]
    largest = max(values, default=0.0) or 1.0
    return [float(layer.options.get("symbol-size", LARGEST_SYMBOL_SIZE)) * (value / largest) ** 0.5 for value in values]


def layer_spec(layer, number, project, who):
    """What is drawn of a layer: for each row that is on the map, its number in the table (rows) and its rings there (on_map),
    and how they look."""
    options = layer.options
    on_map = projected_shapes(layer.shapes, project)
    drawn = [row for row, rings in enumerate(on_map) if rings]
    columns = table_columns(layer.table, who)
    fill = None
    if "fill" in options:
        column = str(options["fill"])
        values = column_values(find_column(columns, column, who))
        fill = color_scale(options, column, column, [number_or_none(values[row]) for row in drawn], "viridis", None, who)
    names = None
    if "names" in options and not is_off(options["names"]):
        column = "NAME" if options["names"] is True else str(options["names"])
        values = column_values(find_column(columns, column, who))
        names = [(row, cell_text(values[row])) for row in drawn if cell_text(values[row])]
    over_another = number > 0 and fill is None
    return {"layer": layer, "kind": layer.kind, "rows": drawn, "on_map": [on_map[row] for row in drawn],
            "fill": fill, "colors": None if fill else layer_colors(layer, number, drawn, who),
            "edge_color": str(options.get("edge-color", "white" if fill else BORDER_COLOR if over_another else "gray")),
            "edge_width": float(options.get("edge-width", 0.3 if fill else BORDER_WIDTH if over_another else 0.5)),
            "line_width": float(options.get("line-width", LINE_WIDTH)),
            "symbol": str(options.get("symbol", "circle")),
            "sizes": symbol_sizes(layer, drawn, who) if layer.kind == "points" else None,
            "opacity": float(options.get("opacity", 1.0)),
            "names": names and names_on_map(names, on_map, layer.kind),
            "name_gap": None if layer.kind != "points" else max(symbol_sizes(layer, drawn, who), default=0.0) / 2 + NAME_GAP,
            "label": str(options["label"]) if "label" in options else None}


def cell_text(value, number_format=None):
    """A value of a table as the map writes it, a number in the format if there is one: nothing for a missing value."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return ""
    return formatted_number(value, number_format) if number_format and is_number(value) else to_display_string(value)


def names_on_map(names, on_map, kind):
    """(x, y, name) for each (row, name): the largest places' first, since a name that would cover another is left out."""
    if kind == "places":
        names = sorted(names, key=lambda one: -max(np.ptp(ring[:, 0]) * np.ptp(ring[:, 1]) for ring in on_map[one[0]]))
        middles = [center_of(on_map[row]) for row, _ in names]
    else:                                                   # a line's or a group of points' name goes at the middle one
        middles = [on_map[row][0][len(on_map[row][0]) // 2] for row, _ in names]
    return [(float(x), float(y), name) for (x, y), (_, name) in zip(middles, names)]


# ---------------------------------------------------------------------------
# A map of them
# ---------------------------------------------------------------------------

def layer_list(layers, who):
    """The layers, a list of them or one alone, and a table is a layer with no options."""
    if isinstance(layers, MapLayer):
        return [layers]
    if is_table(layers) and layers is not NIL:
        return [map_layer(layers)]
    found = [map_layer(one) if is_table(one) and one is not NIL else one for one in pairs_to_list(layers)]
    for one in found:
        if not isinstance(one, MapLayer):
            raise LispError("%s: expected layers, which map-layer makes, not %s" % (who, _brief(one)))
    if not found:
        raise LispError("%s: there are no layers to draw" % who)
    return found


def build_layers_spec(layers, options, who):
    """The spec for (plot-map-layers layers [options]), and for clickable-map's picture."""
    if matplotlib is None:
        raise LispError("%s: matplotlib is not installed (pip install matplotlib)" % who)
    options = options if isinstance(options, dict) else keyword_options(options, MAP_OPTIONS, who)
    layers = layer_list(layers, who)
    area = layers[0]                                        # what the map is fitted to: :area's places, or the first layer's
    if options.get("area", NIL) is not NIL:
        area = layer_list(options["area"], who)[0]
    outlined = [shape for shape in area.shapes if shape.rings]
    if not outlined:
        raise LispError("%s: %s has no places to fit the map to" % (who, ":area" if area is not layers[0] else "the first layer"))
    project, extent = fitted_projection(outlined)
    project_others = overlay_projection(outlined, project)
    fitted = [rings for rings in projected_shapes(outlined, project) if rings]
    if extent is None:
        points = np.vstack([ring for rings in fitted for ring in rings])
        (left, bottom), (right, top) = points.min(axis=0), points.max(axis=0)
    else:
        left, right, bottom, top = extent
    across = max(right - left, top - bottom) or 1.0         # (one point has no size: a kilometer around it)
    margin = 0.02 * across
    extent = (left - margin, right + margin, bottom - margin, top + margin)

    width = float(options.get("width", MAP_WIDTH))
    height = options.get("height")
    if height is None:                                      # as tall as the map is, for its width, and room for a title and legend
        height = min(TALLEST_MAP, max(SHORTEST_MAP, 0.85 * width * (extent[3] - extent[2]) / (extent[1] - extent[0]) + 1.0))
    return {"kind": "map-layers", "title": str(options.get("title", "")), "width": width, "height": float(height),
            "extent": extent, "legend": not is_off(options.get("legend", True)),
            "layers": [layer_spec(layer, number, project if layer is area else project_others, who)
                       for number, layer in enumerate(layers)],
            "cities": cities_on_map(options.get("cities"), area, outlined, project, who)}


def cities_on_map(option, area, outlined, project, who):
    """:cities, as plot-map has it: the cities in the places that the map is fitted to."""
    if option is None or is_off(option):
        return None
    if area.kind != "places":
        raise LispError("%s: :cities names the cities in places, and the map is fitted to %s: give places as :area" % (who, area.kind))
    shown = [(shape, rings) for shape, rings in zip(outlined, projected_shapes(outlined, project)) if rings]
    return map_cities(option, [shape for shape, _ in shown], [rings for _, rings in shown], project, who)


def add_layer(ax, one, number):
    """Draw a layer on ax, over those before it. Returns what matplotlib calls it, a collection, for its color bar."""
    colors = None if one["fill"] else ["none" if color is None else color for color in one["colors"]]
    style = {"alpha": one["opacity"], "zorder": 1 + number / 100}           # (below the names, which are at 5)
    if one["kind"] == "places":
        patches = [matplotlib.patches.PathPatch(outline_path(rings)) for rings in one["on_map"]]
        drawn = matplotlib.collections.PatchCollection(patches, edgecolor=one["edge_color"], linewidth=one["edge_width"], **style)
        if colors:
            drawn.set_facecolor(colors)
    elif one["kind"] == "lines":
        # a row may have several parts: each is a segment, with the row's color or value
        rows = [row for row, rings in enumerate(one["on_map"]) for _ in rings]
        drawn = matplotlib.collections.LineCollection([part for rings in one["on_map"] for part in rings],
                                                      linewidths=one["line_width"], **style)
        if colors:
            drawn.set_color([colors[row] for row in rows])
    else:
        rows = [row for row, rings in enumerate(one["on_map"]) for _ in np.vstack(rings)]
        points = np.vstack([np.vstack(rings) for rings in one["on_map"]]) if rows else np.zeros((0, 2))
        drawn = ax.scatter(points[:, 0], points[:, 1], s=[one["sizes"][row] ** 2 for row in rows], marker=SYMBOLS[one["symbol"]],
                           c=[colors[row] for row in rows] if colors else None, linewidths=0.5, **style)
    if one["fill"]:
        values = one["fill"]["values"]
        color_by_values(drawn, one["fill"] if one["kind"] == "places" else dict(one["fill"], values=[values[row] for row in rows]))
    if one["kind"] != "points":                             # (scatter has added its own)
        ax.add_collection(drawn)
    return drawn


def legend_key(one):
    """A layer's entry in the legend: a patch of its color, a line, or its symbol -- of its first row's color."""
    color = NO_DATA_COLOR if one["fill"] else next((color for color in one["colors"] if color is not None), "none")
    if one["kind"] == "places":
        return matplotlib.patches.Patch(facecolor=color, edgecolor=one["edge_color"])
    if one["kind"] == "lines":
        return matplotlib.lines.Line2D([], [], color=color, linewidth=max(one["line_width"], 1.0))
    return matplotlib.lines.Line2D([], [], color=color, marker=SYMBOLS[one["symbol"]], markersize=KEY_SYMBOL_SIZE, linestyle="none")


def draw(fig, ax, spec):
    """Draw a map-layers spec on ax: the layers in order, the legend, and then the names."""
    ax.clear()
    ax.set_aspect("equal")
    ax.set_axis_off()
    left, right, bottom, top = spec["extent"]
    for number, one in enumerate(spec["layers"]):
        drawn = add_layer(ax, one, number)
        if one["fill"] and spec["legend"]:
            draw_color_bar(fig, ax, drawn, one["fill"])
    ax.set_xlim(left, right)
    ax.set_ylim(bottom, top)
    ax.set_title(spec["title"])
    labeled = [one for one in spec["layers"] if one["label"] is not None]
    if labeled and spec["legend"]:
        ax.legend([legend_key(one) for one in labeled], [one["label"] for one in labeled], loc="upper center",
                  bbox_to_anchor=(0.5, 0.0), ncol=min(len(labeled), 4), frameon=False, fontsize=rcParams["font.size"])
    fig.tight_layout()
    fig.tight_layout()          # (again: the first only then knows the shape the map's equal aspect leaves it)
    labels = Labels(fig, ax)
    if spec["cities"]:
        draw_cities(labels, spec["cities"])
    for one in reversed(spec["layers"]):                    # the layer on top has its names written first
        if one["names"]:
            write_layer_names(labels, one)


def write_layer_names(labels, one):
    """A layer's names: on its places or lines, or beside its points (right of the symbol, or else left, above, or below it)."""
    if one["kind"] != "points":
        write_names(labels, one["names"], None, NAME_FONT_SIZE)
        return
    gap = one["name_gap"]
    positions = [(gap, 0, "left", "center"), (-gap, 0, "right", "center"), (0, gap, "center", "bottom"), (0, -gap, "center", "top")]
    for x, y, name in one["names"]:
        labels.write(x, y, name, positions, NAME_FONT_SIZE)


def summary_text(spec):
    """What the console shows for a map of layers, in place of drawing it."""
    lines = [("[map] " + spec["title"]).rstrip()]
    for one in spec["layers"]:
        line = "  %d %s" % (len(one["rows"]), one["kind"])
        if one["label"]:
            line = "  %s: %s" % (one["label"], line.strip())
        if one["fill"]:
            line += ", %d colored by %s" % (sum(1 for v in one["fill"]["values"] if v is not None), one["fill"]["column"])
        lines.append(line)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# The picture that can be clicked
# ---------------------------------------------------------------------------

def path_text(rings, closed):
    """An outline on the page, as SVG's path language writes it ("M1,2L3,4Z"), to the half pixel. Points that fall on the one
    before are left out, which is most of them, for a detailed file. None if nothing is left: a place smaller than that."""
    pieces = []
    for ring in rings:
        steps = np.rint(ring * STEPS_PER_PIXEL)
        moved = np.ones(len(steps), dtype=bool)
        moved[1:] = np.any(steps[1:] != steps[:-1], axis=1)
        steps = steps[moved]
        if len(steps) >= (4 if closed else 2):              # (a triangle has 4: the last point is the first again)
            pieces.append("M" + "L".join("%g,%g" % (x, y) for x, y in (steps / STEPS_PER_PIXEL).tolist()) + ("Z" if closed else ""))
    return "".join(pieces) or None


def dot_text(x, y, radius, attributes):
    return '<circle cx="%.1f" cy="%.1f" r="%.1f" %s/>' % (x, y, radius, attributes)


def layer_parts(one, number, to_page, page_box):
    """The SVG of a layer's places, to put over the map: what the mouse is on, and a click is of. to_page: turns points on the
    map into pixels on the page; page_box: the part of the page that the map is in, (left, top, right, bottom)."""
    options = one["layer"].options
    if "click" not in options and "tooltip" not in options:
        return []                                           # (and a layer below this one can be clicked through it)
    tooltips = None
    if isinstance(options.get("tooltip"), str):
        column = str(options["tooltip"])
        # (the numbers that color the places are written as the color bar writes them)
        number_format = one["fill"]["format"] if one["fill"] and one["fill"]["column"] == column else None
        values = column_values(find_column(table_columns(one["layer"].table, "map-layer"), column, "map-layer"))
        tooltips = [cell_text(value, number_format) for value in values]
    left, top, right, bottom = page_box
    parts = []
    for position, (row, rings) in enumerate(zip(one["rows"], one["on_map"])):
        on_page = [to_page(ring) for ring in rings]
        points = np.vstack(on_page)
        (low_x, low_y), (high_x, high_y) = points.min(axis=0), points.max(axis=0)
        if high_x < left or low_x > right or high_y < top or low_y > bottom:
            continue                                        # off the map
        name = "%d:%d" % (number, row)
        attributes = ['class="%s%s"' % (PLACE_CLASS, " %s-line" % PLACE_CLASS if one["kind"] == "lines" else "")]
        if "click" in options:
            attributes.append('data-click="%s"' % name)
        if tooltips is not None:
            attributes.append('data-tooltip="%s"' % html.escape(tooltips[row]))
        elif "tooltip" in options:
            attributes.append('data-hover="%s"' % name)
        attributes = " ".join(attributes)
        if one["kind"] == "points":
            radius = max(POINT_REACH, one["sizes"][position] / 72 * PIXELS_PER_INCH / 2)
            parts.append("<g %s>%s</g>" % (attributes, "".join(dot_text(x, y, radius, "") for x, y in points)))
            continue
        path = path_text(on_page, one["kind"] == "places")
        if path is None:                                    # too small to have an outline: a dot, so that it can still be found
            parts.append(dot_text((low_x + high_x) / 2, (low_y + high_y) / 2, 1.0, attributes))
        else:
            parts.append('<path %s fill-rule="evenodd" d="%s"/>' % (attributes, path))
    return parts


def map_svg(spec):
    """The picture of a map whose places can be clicked: an <svg> element, as text."""
    fig = Figure(figsize=(spec["width"], spec["height"]), dpi=PIXELS_PER_INCH * DOTS_PER_PIXEL)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    draw(fig, ax, spec)
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png")
    image = base64.b64encode(buffer.getvalue()).decode("ascii")

    width, height = spec["width"] * PIXELS_PER_INCH, spec["height"] * PIXELS_PER_INCH

    def to_page(points):                                    # (matplotlib's pixels are counted up from the bottom)
        pixels = ax.transData.transform(points) / DOTS_PER_PIXEL
        return np.column_stack([pixels[:, 0], height - pixels[:, 1]])
    x0, x1, y0, y1 = spec["extent"]
    (left, bottom), (right, top) = to_page(np.array([[x0, y0], [x1, y1]]))
    parts = []
    for number, one in enumerate(spec["layers"]):
        parts += layer_parts(one, number, to_page, (left, top, right, bottom))
    # the page shows the part of the picture that has something in it
    drawn = fig.get_tightbbox()                             # (in inches, up from the bottom)
    view_left, view_right = max(0, drawn.x0 * PIXELS_PER_INCH - PAGE_MARGIN), min(width, drawn.x1 * PIXELS_PER_INCH + PAGE_MARGIN)
    view_top = max(0, height - drawn.y1 * PIXELS_PER_INCH - PAGE_MARGIN)
    view_bottom = min(height, height - drawn.y0 * PIXELS_PER_INCH + PAGE_MARGIN)
    view = (view_right - view_left, view_bottom - view_top, view_left, view_top, view_right - view_left, view_bottom - view_top)
    # the inner <svg> is as big as the map itself, and keeps what is over it from reaching past its edges
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%.1f" height="%.1f" viewBox="%.1f %.1f %.1f %.1f" '
            'style="max-width:100%%;height:auto">'
            '<style>%s</style><image href="data:image/png;base64,%s" width="%g" height="%g"/>'
            '<svg x="%.1f" y="%.1f" width="%.1f" height="%.1f" viewBox="%.1f %.1f %.1f %.1f">%s</svg></svg>'
            % (*view, PLACE_STYLE, image, width, height,
               left, top, right - left, bottom - top, left, top, right - left, bottom - top, "".join(parts)))


class ClickableMap:
    """What a clickable-map widget shows now: its spec, and the options it was made with. The widget is a column of the picture, a
    box for the widget that the last click returned, and, unless it was given another :output, a place for what it displayed."""

    def __init__(self, options):
        self.options = options
        self.spec = None
        self.picture = self.answer = self.output = None     # the widgets

    def show(self, layers, options, who):
        self.options = dict(self.options, **options)
        self.spec = build_layers_spec(layers, self.options, who)

    def layer_and_row(self, name):
        """The layer, and the row of its table, of the place that the page calls name ("0:15"); None if it isn't on the map any
        more: the map has been changed since the page was clicked."""
        number, row = (int(part) for part in name.split(":"))
        layers = self.spec["layers"]
        if number >= len(layers) or row >= len(layers[number]["layer"].shapes):
            return None
        layer = layers[number]["layer"]
        return layer, table_row(layer.table, row)

    def clicked(self, change):
        """A click on a place: calls its layer's :click with its row. Under the map goes what that displays, in place of what the
        last click did, and what it returns, if that is a widget or text."""
        found = self.layer_and_row(without_time(change["new"]))
        if found is None or "click" not in found[0].options:
            return
        layer, row = found
        self.output.clear_output()
        self.answer.children = ()

        def click(place):
            answer = apply_proc(layer.options["click"], [place])
            if is_widget(answer):
                self.answer.children = (answer,)
            elif isinstance(answer, LispString):
                print(answer)
        callback(click, {"output": self.output}, lambda place: [place])(row)

    def tooltip(self, name):
        """The tooltip of a place: what its layer's :tooltip function returns for its row."""
        found = self.layer_and_row(name)
        if found is None or "tooltip" not in found[0].options:
            return ""
        return tooltip_text(found[0].options["tooltip"], [found[1]])


def clickable_map(layers, *options):
    """(clickable-map layers [:title t :width w :height h :legend #f :cities n :area places :output out]) -- a widget: a map of the
    layers, which map-layer makes, the first at the bottom. Clicking a place of a layer that has :click calls that function with
    the place's row; what it displays, and the widget or text it returns, are shown under the map until the next click. The map is
    fitted to the first layer, or to the places of :area."""
    who = "clickable-map"
    widgets = _ipywidgets(who)
    options = keyword_options(options, WIDGET_OPTIONS, who)
    output = output_widget(options.pop("output", NIL), who)
    shown = ClickableMap({})
    shown.show(layers, options, who)
    shown.picture = picture_widget(map_svg(shown.spec), shown.clicked, shown.tooltip)
    shown.answer = widgets.VBox()
    shown.output = output or widgets.Output()
    box = widgets.VBox(children=[shown.picture, shown.answer] + ([] if output else [shown.output]))
    box._clickable_map = shown
    return box


def map_of(widget):
    """The ClickableMap of a widget that clickable-map made, or None for any other."""
    return getattr(widget, "_clickable_map", None)


def clickable_map_set(widget, layers, *options):
    """(clickable-map-set! map layers [options]) -- draws other layers in a widget that clickable-map made: the same ones with other
    colors, say. The options it was made with stay, but for those given here. What is under the map stays too."""
    who = "clickable-map-set!"
    shown = map_of(check_widget(widget, who))
    if shown is None:
        raise LispError("%s: expected a widget made by clickable-map, not a %s" % (who, type(widget).__name__))
    shown.show(layers, keyword_options(options, MAP_OPTIONS, who), who)
    shown.picture.children[0].value = map_svg(shown.spec)
    return NIL


BUILTINS = {
    "map-layer": map_layer,
}
