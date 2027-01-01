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

Zooming and panning are in lisp_map_zoom.py, which says what a "view" is. For one that isn't the whole map, matplotlib draws that
part alone, as large as the whole was, and it is put in the same place, with the title and the legends of the whole map around it.
"""

import base64
import html
import io
import uuid

import numpy as np

from lisp_core import LispError, LispString, NIL, apply_proc, keyword_options, pairs_to_list, to_display_string
from lisp_tables import column_values, find_column, is_table, table_columns, table_row
from lisp_maps import (BORDER_COLOR, BORDER_WIDTH, NAME_FONT_SIZE, NO_DATA_COLOR, PLAIN_COLOR, Labels, area_correction, center_of, color_by_values,
                       color_scale, draw_cities, draw_color_bar, fitted_projection, has_insets, legend_values, map_cities, number_or_none,
                       outline_path, overlay_projection, projected_shapes, symbol_style, value_text, write_names)
from lisp_map_classes import colors_by_kind, in_kinds
from lisp_map_zoom import (BUTTONS_HEIGHT, BUTTONS_WIDTH, FRAME_CLASS, MAP_CLASS, VIEW_CLASS, WHOLE_MAP, WINDOW_CLASS, ZOOM_STYLE, ZOOMED_CLASS,
                           typed_view, view_text, zoom_buttons)
from lisp_pictures import CHOSEN_CLASS, hidden_text_box, picture_widget, tooltip_text, without_time
from lisp_plot_chart import SYMBOLS, formatted_number, is_number, is_off, number_format
from lisp_shapefiles import LineShape, PointShape, Shape
from lisp_widgets import _brief, _ipywidgets, callback, check_function, check_widget, is_widget, output_widget

try:
    import matplotlib
    import matplotlib.collections
    import matplotlib.colors
    import matplotlib.legend
    import matplotlib.lines
    import matplotlib.patches
    import matplotlib.path
    import matplotlib.transforms
    from matplotlib import rcParams
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
except ImportError:
    matplotlib = None           # (checked before anything is drawn)

LAYER_OPTIONS = ["color", "fill", "fill-label", "colors", "log", "fill-min", "fill-max", "format", "edge-color", "edge-width",
                 "line-width", "symbol", "symbol-size", "symbol-color", "size", "size-max", "size-label", "size-format", "opacity", "names",
                 "label", "click", "tooltip", "categories", "classes", "class-method", "shown"]
# Any of these puts a symbol on each place of a layer of areas
SYMBOL_OPTIONS = ["symbol", "symbol-size", "symbol-color", "size"]
MAP_OPTIONS = ["title", "width", "height", "legend", "cities", "area", "insets"]
WIDGET_OPTIONS = MAP_OPTIONS + ["output", "checkboxes"]

# The colors of layers of lines or points that don't say (the layer's number picks one), dark enough to see over places
LAYER_COLORS = ["tab:blue", "tab:red", "tab:green", "tab:purple", "tab:orange", "tab:brown"]
MAP_WIDTH = 8.0                 # inches
SHORTEST_MAP, TALLEST_MAP = 3.0, 12.0       # inches, unless :height says
LINE_WIDTH = 1.0                # points
SYMBOL_SIZE = 6.0               # points: the symbols' width
LARGEST_SYMBOL_SIZE = 20.0      # points: the largest symbol's width, when :size makes them differ
PLACE_SYMBOL_COLOR = "tab:red"  # a symbol on an area, unless :symbol-color says
LAYOUT_TIMES = 4                # how often the map is fitted around its legends: each time it starts from the shape that the one
                                # before left it, since the map's height follows from its width
LEGEND_COLUMNS = 4              # how many entries are side by side in the legend
LEAST_KEY_ROOM = 0.7            # of an entry in the legend, in letter heights: what matplotlib gives it
KEY_SYMBOL_SIZE = 7.0           # points: a symbol in the legend
SYMBOLS_ORDER = 3               # where the symbols on places are drawn: over the layers, which are at 1, and under the names, at 5
NAME_GAP = 2.0                  # points: between a symbol and its name

# The picture on the page
PIXELS_PER_INCH = 96
DOTS_PER_PIXEL = 2              # the map has more dots than the page has pixels, to be sharp on a good screen
STEPS_PER_PIXEL = 2             # the outlines over it are in half pixels: finer than that would only make the page slower
LINE_REACH = 9                  # pixels: how wide a line is to the mouse, since a thin one is hard to point at
POINT_REACH = 5                 # pixels: the least radius of a point to the mouse
CHECKBOX_GAP = 20               # pixels: between two of the layers' checkboxes
PAGE_MARGIN = 6                 # pixels: around the map, its title, and its legends
CLIP_MARGIN = 20                # pixels: how far past the edge of the map an outline goes before it is cut off
# What the mouse being on a place looks like, and the last one clicked: an outline, since a tint would change the color that stands
# for the place's value. A line is instead drawn over, wide and see-through.
PLACE_CLASS = "morris-lisp-place"
PLACE_STYLE = """
.PLACE { fill: transparent; stroke: transparent; stroke-width: 2; vector-effect: non-scaling-stroke; pointer-events: all; }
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
    :fill-min, :fill-max, :format, and :fill-label as for plot-map; or :fill, a column of words, or :categories, for a color for each
    value, or :classes, how many classes to put numbers in, with :class-method; :edge-color and :edge-width of places; :line-width of lines;
    :symbol, :symbol-size, and :size (a column) of points, or to put a symbol, of :symbol-color, on each place; :opacity; :names, a column to
    write on the map (#t for NAME); :label, its name in the legend and beside its checkbox; :shown, #f to leave it off the map.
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
    for name in ("categories", "classes"):
        if name in options and "fill" not in options:
            raise LispError("%s: :%s says how to color by a column: give the column with :fill" % (who, name))
    if "color" in options and "fill" in options:
        raise LispError("%s: give :color (a color) or :fill (a column), not both" % who)
    kind = kinds.pop() if kinds else "places"
    if kind == "lines" and any(name in options for name in SYMBOL_OPTIONS):
        raise LispError("%s: symbols are for places or points, and this is a layer of lines" % who)
    if kind == "points" and "symbol-color" in options:
        raise LispError("%s: :symbol-color is for the symbols on places: a layer of points has :color" % who)
    if "symbol-color" in options and not isinstance(options["symbol-color"], str):
        check_function(options["symbol-color"], "%s: :symbol-color is a color or a function of a row:" % who)
    if "size-max" in options and not (is_number(options["size-max"]) and options["size-max"] > 0):
        raise LispError("%s: :size-max is the value whose symbol is :symbol-size wide: a number above 0" % who)
    if str(options.get("symbol", "circle")) not in SYMBOLS:
        raise LispError("%s: there's no symbol %s -- the symbols are %s" % (who, options["symbol"], ", ".join(SYMBOLS)))
    for name in ("edge-width", "line-width", "symbol-size", "opacity"):
        if name in options and not (is_number(options[name]) and options[name] >= 0):
            raise LispError("%s: :%s is a number, 0 or more, not %s" % (who, name, _brief(options[name])))
    if options.get("opacity", 1) > 1:
        raise LispError("%s: :opacity is from 0, which can't be seen, to 1, which is solid" % who)
    return MapLayer(table, shapes, kind, options)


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
    return colors_of_rows(color, layer, drawn, who)


def colors_of_rows(color, layer, drawn, who):
    """The color of each row drawn, from a color, or a function of a row that returns one."""
    if isinstance(color, str):
        return [checked_color(color, who)] * len(drawn)
    return [checked_color(apply_proc(color, [table_row(layer.table, row)]), who) for row in drawn]


def symbol_scale(layer, drawn, who):
    """What :size, a column, says of a layer's symbols: each row's value, the value (most) whose symbol is so many points wide
    (width), and what the legend says. None without :size."""
    options = layer.options
    if "size" not in options:
        return None
    column = str(options["size"])
    values = column_values(find_column(table_columns(layer.table, who), column, who))
    values = [max(number_or_none(values[row]) or 0.0, 0.0) for row in drawn]
    largest = max(values, default=0.0)
    return {"column": column, "values": values, "most": float(options.get("size-max", largest)) or 1.0,
            "width": float(options.get("symbol-size", LARGEST_SYMBOL_SIZE)), "label": str(options.get("size-label", column)),
            "legend_values": legend_values(largest), "format": number_format(options.get("size-format"), who, ":size-format")}


def symbol_width(value, scale, symbol):
    """The width, in points, of the symbol of a value: its area is in proportion to the value, and the same whatever its shape is."""
    return scale["width"] * (area_correction(symbol) * value / scale["most"]) ** 0.5


def symbol_sizes(layer, drawn, scale):
    """The width, in points, of each row's symbol: all the same without a scale. With one, a row with no value, or a value of 0 or
    less, isn't drawn (its size is 0)."""
    if scale is None:
        return [float(layer.options.get("symbol-size", SYMBOL_SIZE))] * len(drawn)
    symbol = str(layer.options.get("symbol", "circle"))
    return [symbol_width(value, scale, symbol) for value in scale["values"]]


def symbols_on_places(layer, drawn, on_map, sizes, who):
    """The symbols on a layer of areas, each on the middle of its place, the largest first, so that the small ones stay in sight:
    (row, x, y, size, color) of each. None if the layer has no symbols."""
    if layer.kind != "places" or not any(name in layer.options for name in SYMBOL_OPTIONS):
        return None
    colors = colors_of_rows(layer.options.get("symbol-color", PLACE_SYMBOL_COLOR), layer, drawn, who)
    symbols = [(row, *map(float, center_of(on_map[row])), size, color)
               for row, size, color in zip(drawn, sizes, colors) if size > 0 and color is not None]
    return sorted(symbols, key=lambda symbol: -symbol[3])


def layer_spec(layer, number, project, who):
    """What is drawn of a layer: for each row that is on the map, its number in the table (rows) and its rings there (on_map),
    and how they look."""
    options = layer.options
    on_map = projected_shapes(layer.shapes, project)
    drawn = [row for row, rings in enumerate(on_map) if rings]
    columns = table_columns(layer.table, who)
    fill = kinds = None                                     # colors along a scale, or for each kind: see lisp_map_classes.py
    if "fill" in options:
        column = str(options["fill"])
        values = column_values(find_column(columns, column, who))
        values = [values[row] for row in drawn]
        if in_kinds(values, options):
            kinds = colors_by_kind(values, options, column, who)
        else:
            fill = color_scale(options, column, column, [number_or_none(value) for value in values], "viridis", None, who)
    names = None
    if "names" in options and not is_off(options["names"]):
        column = "NAME" if options["names"] is True else str(options["names"])
        values = column_values(find_column(columns, column, who))
        names = [(row, cell_text(values[row])) for row in drawn if cell_text(values[row])]
    filled = fill is not None or kinds is not None
    over_another = number > 0 and not filled
    scale = symbol_scale(layer, drawn, who)
    sizes = symbol_sizes(layer, drawn, scale)
    return {"layer": layer, "kind": layer.kind, "rows": drawn, "on_map": [on_map[row] for row in drawn],
            "shown": not is_off(options.get("shown", True)), "fill": fill, "kinds": kinds,
            "colors": None if fill else kinds["colors"] if kinds else layer_colors(layer, number, drawn, who),
            "edge_color": str(options.get("edge-color", "white" if filled else BORDER_COLOR if over_another else "gray")),
            "edge_width": float(options.get("edge-width", 0.3 if filled else BORDER_WIDTH if over_another else 0.5)),
            "line_width": float(options.get("line-width", LINE_WIDTH)),
            "symbol": str(options.get("symbol", "circle")),
            "sizes": sizes if layer.kind == "points" else None,
            "symbols": symbols_on_places(layer, drawn, on_map, sizes, who), "scale": scale,
            "opacity": float(options.get("opacity", 1.0)),
            "names": names and names_on_map(names, on_map, layer.kind),
            "name_gap": None if layer.kind != "points" else max(sizes, default=0.0) / 2 + NAME_GAP,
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


def area_layers(option, layers, who):
    """The layers that the map is fitted to: the first one, or what :area says: "all" of them, or places of its own, which needn't be
    on the map."""
    if option is NIL:
        return layers[:1]
    if isinstance(option, str):
        if str(option) != "all":
            raise LispError("%s: :area is \"all\", or a table of places, a layer, or a list of them, not %s" % (who, _brief(option)))
        return layers
    return layer_list(option, who)


def build_layers_spec(layers, options, who):
    """The spec for (plot-map-layers layers [options]), and for clickable-map's picture."""
    if matplotlib is None:
        raise LispError("%s: matplotlib is not installed (pip install matplotlib)" % who)
    options = options if isinstance(options, dict) else keyword_options(options, MAP_OPTIONS, who)
    layers = layer_list(layers, who)
    area = area_layers(options.get("area", NIL), layers, who)
    outlined = [shape for layer in area for shape in layer.shapes if shape.rings]
    if not outlined:
        raise LispError("%s: %s has no places to fit the map to" % (who, "the first layer" if options.get("area", NIL) is NIL else ":area"))
    project, extent = fitted_projection(outlined, has_insets(options))
    project_others = overlay_projection(outlined, project, has_insets(options))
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
            "layers": [layer_spec(layer, number, project if layer in area else project_others, who)
                       for number, layer in enumerate(layers)],
            "cities": cities_on_map(options, area, project, who)}


def cities_on_map(options, area, project, who):
    """:cities, as plot-map has it: the cities in the places that the map is fitted to."""
    option = options.get("cities")
    if option is None or is_off(option):
        return None
    outlined = [shape for layer in area if layer.kind == "places" for shape in layer.shapes if shape.rings]
    if not outlined:
        raise LispError("%s: :cities names the cities in places, and the map is fitted to %s: give places as :area"
                        % (who, area[0].kind))
    shown = [(shape, rings) for shape, rings in zip(outlined, projected_shapes(outlined, project)) if rings]
    return map_cities(option, [shape for shape, _ in shown], [rings for _, rings in shown], project, who,
                      has_insets(options))


def add_symbols(ax, one, number):
    """Draw the symbols on a layer's places. They go over every layer's areas and lines, as plot-map's do."""
    if not one["symbols"]:
        return
    _, x, y, sizes, colors = zip(*one["symbols"])
    ax.scatter(x, y, s=[size ** 2 for size in sizes], zorder=SYMBOLS_ORDER + number / 100, **symbol_style(colors, one["symbol"]))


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


def symbol_color(one):
    """The color of a layer's symbols in the legend: its first one's."""
    if one["symbols"]:
        return one["symbols"][0][4]
    return NO_DATA_COLOR if one["fill"] or one["kinds"] else next((color for color in one["colors"] if color is not None), "none")


def same_scales(layers):
    """The layers whose symbols have sizes, in lists of those on the same scale."""
    groups = {}
    for one in layers:
        scale = one["scale"]
        if scale and scale["legend_values"]:
            groups.setdefault((scale["label"], scale["most"], scale["width"], scale["format"]), []).append(one)
    return list(groups.values())


def size_keys(ax, layers):
    """The entries in the legend that say what the sizes of the symbols of some layers, all on the same scale, mean: (drawn, value as
    text) of each. They are like the layer's symbols, or gray circles if they stand for several layers'."""
    color, symbol = (symbol_color(layers[0]), layers[0]["symbol"]) if len(layers) == 1 else ("gray", "circle")
    scale = max((one["scale"] for one in layers), key=lambda scale: scale["legend_values"][0])
    return [(ax.scatter([], [], s=symbol_width(value, scale, symbol) ** 2, **symbol_style(color, symbol)), value_text(value, scale))
            for value in scale["legend_values"]]


def plain_title(text):
    """A legend's title, in which matplotlib would take a $ for the start of mathematics."""
    return text.replace("$", "\\$")


def kinds_heading(one):
    """What the legend calls the colors of a layer's kinds: "roads: type", or just "type" if the layer has no :label."""
    return one["kinds"]["label"] if one["label"] is None else "%s: %s" % (one["label"], one["kinds"]["label"])


def draw_kinds_legend(ax, layers):
    """The legend of the layers that are colored by kind, beside the map, where a color bar would be. One layer's has a title, and
    several layers' parts have a heading each."""
    entries = []
    for one in layers:
        if len(layers) > 1:
            entries.append((matplotlib.patches.Patch(facecolor="none", edgecolor="none"), kinds_heading(one)))
        entries += [(kind_key(one, color), words) for words, color in one["kinds"]["entries"]]
    legend = matplotlib.legend.Legend(ax, [key for key, _ in entries], [words for _, words in entries], loc="center left",
                                      title=plain_title(kinds_heading(layers[0])) if len(layers) == 1 else None,
                                      bbox_to_anchor=(1.01, 0.5), frameon=False, fontsize=rcParams["font.size"])
    for text in legend.get_texts():
        text.set_parse_math(False)
    ax.add_artist(legend)
    legend.set_clip_on(False)           # (add_artist clips to the map, and tight_layout leaves clipped things out)


def draw_legend(ax, spec):
    """The legend, under the map: the layers that have a :label, and the sizes of the symbols of those that have a :size. If there
    is nothing in it but one layer's sizes, what they are is its title; otherwise each size says it. What the colors of kinds mean
    is beside the map, but if a color bar is there, it is here too."""
    layers = [one for _, one in shown_layers(spec)]
    entries = [(legend_key(one), one["label"]) for one in layers if one["label"] is not None and not one["kinds"]]
    in_kind = [one for one in layers if one["kinds"]]
    if in_kind and not any(one["fill"] for one in layers):
        draw_kinds_legend(ax, in_kind)
    else:
        entries += [(kind_key(one, color), "%s: %s" % (kinds_heading(one), words))
                    for one in in_kind for words, color in one["kinds"]["entries"]]
    sized = same_scales(layers)
    title = None
    if len(sized) == 1 and not entries:
        title = plain_title(sized[0][0]["scale"]["label"])
        entries = size_keys(ax, sized[0])
    else:
        for layers in sized:
            entries += [(key, "%s: %s" % (layers[0]["scale"]["label"], text)) for key, text in size_keys(ax, layers)]
    if not entries:
        return
    # room for the largest symbol: matplotlib measures a legend's entries in letter heights
    widest = max([symbol_width(one["scale"]["legend_values"][0], one["scale"], one["symbol"]) for layers in sized for one in layers],
                 default=0.0)
    room = max(LEAST_KEY_ROOM, widest / rcParams["font.size"])
    legend = ax.legend([key for key, _ in entries], [text for _, text in entries], title=title, loc="upper center",
                       bbox_to_anchor=(0.5, 0.0), ncol=min(len(entries), LEGEND_COLUMNS), frameon=False, fontsize=rcParams["font.size"],
                       handleheight=room, handlelength=max(2.0, room))
    for text in legend.get_texts():
        text.set_parse_math(False)


def kind_key(one, color):
    """A color in the legend, as the layer's places, lines, or points have it."""
    if one["kind"] == "places":
        return matplotlib.patches.Patch(facecolor=color, edgecolor=one["edge_color"])
    if one["kind"] == "lines":
        return matplotlib.lines.Line2D([], [], color=color, linewidth=max(one["line_width"], 1.0))
    return matplotlib.lines.Line2D([], [], color=color, marker=SYMBOLS[one["symbol"]], markersize=KEY_SYMBOL_SIZE, linestyle="none")


def legend_key(one):
    """A layer's entry in the legend: a patch of its color, a line, or its symbol -- of its first row's color."""
    if one["symbols"]:
        return matplotlib.lines.Line2D([], [], color=symbol_color(one), marker=SYMBOLS[one["symbol"]], markersize=KEY_SYMBOL_SIZE,
                                       linestyle="none")
    return kind_key(one, symbol_color(one))


def shown_layers(spec):
    """(number, layer) of each layer that isn't turned off. The number is its place among them all, by which the page knows it."""
    return [(number, one) for number, one in enumerate(spec["layers"]) if one["shown"]]


def draw_layers(ax, spec):
    """Draw the layers in order on ax, which is fitted to the spec's extent. Returns (layer, what matplotlib calls it) of each one."""
    ax.set_aspect("equal")
    ax.set_axis_off()
    drawn = [(one, add_layer(ax, one, number)) for number, one in shown_layers(spec)]
    for number, one in shown_layers(spec):
        add_symbols(ax, one, number)
    left, right, bottom, top = spec["extent"]
    ax.set_xlim(left, right)
    ax.set_ylim(bottom, top)
    return drawn


def draw_names(fig, ax, spec):
    """Write the names of cities and places, once everything else is on the map. Those that aren't in the part of the map that is
    drawn are left out first, so that as many cities as were asked for are named in it."""
    left, right, bottom, top = spec["extent"]

    def shown(places):
        return [(x, y, name) for x, y, name in places if left <= x <= right and bottom <= y <= top]
    labels = Labels(fig, ax)
    if spec["cities"]:
        draw_cities(labels, dict(spec["cities"], places=shown(spec["cities"]["places"])))
    for _, one in reversed(shown_layers(spec)):             # the layer on top has its names written first
        if one["names"]:
            write_layer_names(labels, one, shown(one["names"]))


def draw(fig, ax, spec):
    """Draw a map-layers spec on ax: the layers, the title and the legends, and then the names."""
    ax.clear()
    for one, drawn in draw_layers(ax, spec):
        if one["fill"] and spec["legend"]:
            draw_color_bar(fig, ax, drawn, one["fill"])
    ax.set_title(spec["title"])
    if spec["legend"]:
        draw_legend(ax, spec)
    for _ in range(LAYOUT_TIMES):
        fig.tight_layout()
    draw_names(fig, ax, spec)


def write_layer_names(labels, one, names):
    """A layer's names, (x, y, name): on its places or lines, or beside its points (right of the symbol, or else left, above, or below it)."""
    if one["kind"] != "points":
        write_names(labels, names, None, NAME_FONT_SIZE)
        return
    gap = one["name_gap"]
    positions = [(gap, 0, "left", "center"), (-gap, 0, "right", "center"), (0, gap, "center", "bottom"), (0, -gap, "center", "top")]
    for x, y, name in names:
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
        if one["kinds"]:
            line += ", colored by %s" % one["kinds"]["column"]
        if not one["shown"]:
            line += ", not shown"
        if one["symbols"] is not None:
            line += ", symbols on %d" % len(one["symbols"])
        if one["scale"]:
            line += ", sized by %s" % one["scale"]["column"]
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


def cut_to_box(ring, box):
    """A place's ring, in pixels, without what is far outside the box (left, top, right, bottom): zoomed in, the rest of a place may
    reach for miles of pixels. The same ring, if it is all near it."""
    left, top, right, bottom = box[0] - CLIP_MARGIN, box[1] - CLIP_MARGIN, box[2] + CLIP_MARGIN, box[3] + CLIP_MARGIN
    (low_x, low_y), (high_x, high_y) = ring.min(axis=0), ring.max(axis=0)
    if low_x >= left and high_x <= right and low_y >= top and high_y <= bottom:
        return ring
    if high_x < left or low_x > right or high_y < top or low_y > bottom:
        return ring[:0]
    return matplotlib.path.Path(ring).clip_to_bbox(matplotlib.transforms.Bbox([[left, top], [right, bottom]])).vertices


def dot_text(x, y, radius, attributes):
    return '<circle cx="%.1f" cy="%.1f" r="%.1f" %s/>' % (x, y, radius, attributes)


def mouse_attributes(one, number):
    """What the script in the page needs to know of a layer's places: a function of a row that returns its SVG attributes. None if
    the layer has neither :click nor :tooltip."""
    options = one["layer"].options
    if "click" not in options and "tooltip" not in options:
        return None
    tooltips = None
    if isinstance(options.get("tooltip"), str):
        column = str(options["tooltip"])
        # (the numbers that color the places, or size their symbols, are written as the legend writes them)
        written = [scale["format"] for scale in (one["fill"], one["kinds"], one["scale"]) if scale and scale["column"] == column and scale["format"]]
        number_format = written[0] if written else None
        values = column_values(find_column(table_columns(one["layer"].table, "map-layer"), column, "map-layer"))
        tooltips = [cell_text(value, number_format) for value in values]

    def attributes(row):
        name = "%d:%d" % (number, row)
        found = ['class="%s%s"' % (PLACE_CLASS, " %s-line" % PLACE_CLASS if one["kind"] == "lines" else "")]
        if "click" in options:
            found.append('data-click="%s"' % name)
        if tooltips is not None:
            found.append('data-tooltip="%s"' % html.escape(tooltips[row]))
        elif "tooltip" in options:
            found.append('data-hover="%s"' % name)
        return " ".join(found)
    return attributes


def symbol_parts(one, number, to_page, page_box):
    """The SVG of the symbols on a layer's places, as layer_parts has of the places: a symbol is its place to the mouse, even where
    it reaches over the next one."""
    attributes_of = mouse_attributes(one, number)
    if attributes_of is None or not one["symbols"]:
        return []
    left, top, right, bottom = page_box
    rows, x, y, sizes, _ = zip(*one["symbols"])
    parts = []
    for row, (across, down), size in zip(rows, to_page(np.column_stack([x, y])), sizes):
        radius = size / 72 * PIXELS_PER_INCH / 2
        if left - radius <= across <= right + radius and top - radius <= down <= bottom + radius:
            parts.append(dot_text(across, down, radius, attributes_of(row)))
    return parts


def layer_parts(one, number, to_page, page_box):
    """The SVG of a layer's places, to put over the map: what the mouse is on, and a click is of. to_page: turns points on the
    map into pixels on the page; page_box: the part of the page that the map is in, (left, top, right, bottom)."""
    attributes_of = mouse_attributes(one, number)
    if attributes_of is None:
        return []                                           # (and a layer below this one can be clicked through it)
    left, top, right, bottom = page_box
    parts = []
    for position, (row, rings) in enumerate(zip(one["rows"], one["on_map"])):
        on_page = [to_page(ring) for ring in rings]
        points = np.vstack(on_page)
        (low_x, low_y), (high_x, high_y) = points.min(axis=0), points.max(axis=0)
        if high_x < left or low_x > right or high_y < top or low_y > bottom:
            continue                                        # off the map
        attributes = attributes_of(row)
        if one["kind"] == "points":
            radius = max(POINT_REACH, one["sizes"][position] / 72 * PIXELS_PER_INCH / 2)
            parts.append("<g %s>%s</g>" % (attributes, "".join(dot_text(x, y, radius, "") for x, y in points)))
            continue
        closed = one["kind"] == "places"
        if closed:
            on_page = [cut_to_box(ring, page_box) for ring in on_page]
            if not any(len(ring) for ring in on_page):
                continue                                    # only the box around it reaches the map
        path = path_text(on_page, closed)
        if path is None:                                    # too small to have an outline: a dot, so that it can still be found
            parts.append(dot_text((low_x + high_x) / 2, (low_y + high_y) / 2, 1.0, attributes))
        else:
            parts.append('<path %s fill-rule="evenodd" d="%s"/>' % (attributes, path))
    return parts


def png_text(fig):
    """A figure's picture, as the text that a page can have in it."""
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


class WholeMap:
    """The picture of a whole map, with its title and legends: the image, its width and height in pixels; frame, the part of it that
    the map itself is in, (left, top, right, bottom); and page, the part that has something in it, which is what the page shows."""

    def __init__(self, spec):
        fig = Figure(figsize=(spec["width"], spec["height"]), dpi=PIXELS_PER_INCH * DOTS_PER_PIXEL)
        FigureCanvasAgg(fig)
        ax = fig.add_subplot(111)
        draw(fig, ax, spec)
        self.image = png_text(fig)
        self.extent = spec["extent"]
        self.width, self.height = spec["width"] * PIXELS_PER_INCH, spec["height"] * PIXELS_PER_INCH
        left, right, bottom, top = self.extent
        # (matplotlib's pixels are counted up from the bottom)
        (x0, y0), (x1, y1) = ax.transData.transform([(left, bottom), (right, top)]) / DOTS_PER_PIXEL
        self.frame = (x0, self.height - y1, x1, self.height - y0)
        drawn = fig.get_tightbbox()                         # (in inches, up from the bottom)
        self.page = (max(0, drawn.x0 * PIXELS_PER_INCH - PAGE_MARGIN), max(0, self.height - drawn.y1 * PIXELS_PER_INCH - PAGE_MARGIN),
                     min(self.width, drawn.x1 * PIXELS_PER_INCH + PAGE_MARGIN),
                     min(self.height, self.height - drawn.y0 * PIXELS_PER_INCH + PAGE_MARGIN))

    def view_extent(self, view):
        """The (left, right, bottom, top), on the map, of a view: its upper left corner and size, as shares of the whole."""
        x, y, size = view
        left, right, bottom, top = self.extent
        return (left + x * (right - left), left + (x + size) * (right - left),
                top - (y + size) * (top - bottom), top - y * (top - bottom))


def view_image(spec, frame):
    """The picture of a part of a map, the spec's extent, to fill the frame: nothing but the layers and the names."""
    left, top, right, bottom = frame
    fig = Figure(figsize=((right - left) / PIXELS_PER_INCH, (bottom - top) / PIXELS_PER_INCH), dpi=PIXELS_PER_INCH * DOTS_PER_PIXEL)
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    draw_layers(ax, spec)
    draw_names(fig, ax, spec)
    return png_text(fig)


def map_svg(spec, whole, view=WHOLE_MAP, fit=1, layers=1):
    """The picture of a map whose places can be clicked: an <svg> element, as text. spec's extent is what a view of the whole map (a
    WholeMap) shows; fit and layers are the numbers that lisp_map_zoom.py's script goes by."""
    left, top, right, bottom = frame = whole.frame
    width, height = right - left, bottom - top
    x0, x1, y0, y1 = spec["extent"]

    def to_page(points):
        return np.column_stack([left + (points[:, 0] - x0) / (x1 - x0) * width, top + (y1 - points[:, 1]) / (y1 - y0) * height])
    parts = []
    for number, one in shown_layers(spec):
        parts += layer_parts(one, number, to_page, frame)
    for number, one in shown_layers(spec):                  # (over all the places, as they are drawn)
        parts += symbol_parts(one, number, to_page, frame)

    name = "morris-lisp-map-" + uuid.uuid4().hex            # (the image is shown twice, but is in the page once)
    box = 'x="%.3f" y="%.3f" width="%.3f" height="%.3f"' % (left, top, width, height)
    # the whole map, as large as it would be at this view's scale: seen at the edges, until they are drawn too
    x, y, size = view
    inside = ('<svg x="%.3f" y="%.3f" width="%.3f" height="%.3f" viewBox="%.3f %.3f %.3f %.3f"><use href="#%s"/></svg>'
              % (left - x / size * width, top - y / size * height, width / size, height / size, left, top, width, height, name))
    zoomed = view != WHOLE_MAP
    if zoomed:
        inside += '<image href="%s" %s preserveAspectRatio="none"/>' % (view_image(spec, frame), box)
    page_left, page_top, page_right, page_bottom = whole.page
    page_left -= BUTTONS_WIDTH                              # (beside the map, so that they cover none of it)
    buttons_top = max(page_top, top)
    page_bottom = max(page_bottom, buttons_top + BUTTONS_HEIGHT)
    page_width, page_height = page_right - page_left, page_bottom - page_top
    return ('<svg xmlns="http://www.w3.org/2000/svg" class="%s%s" data-view="%s" data-fit="%d" data-layers="%d" '
            'width="%.1f" height="%.1f" viewBox="%.1f %.1f %.1f %.1f" style="max-width:100%%;height:auto">'
            '<style>%s</style><image id="%s" href="%s" width="%g" height="%g"/><rect class="%s" %s fill="white"/>'
            '<svg class="%s" %s viewBox="%.3f %.3f %.3f %.3f">%s%s</svg>%s</svg>'
            % (MAP_CLASS, " " + ZOOMED_CLASS if zoomed else "", view_text(view), fit, layers,
               page_width, page_height, page_left, page_top, page_width, page_height,
               PLACE_STYLE + ZOOM_STYLE, name, whole.image, whole.width, whole.height, FRAME_CLASS, box,
               WINDOW_CLASS, box, left, top, width, height, inside, "".join(parts), zoom_buttons(page_left, buttons_top)))


class ClickableMap:
    """What a clickable-map widget shows now: its spec, whose extent is the part of the map that is seen; the whole map's picture; the
    view, which says what part that is; and the options it was made with. The widget is a column of the picture, a
    box for the widget that the last click returned, and, unless it was given another :output, a place for what it displayed."""

    def __init__(self, options):
        self.options = options
        self.spec = self.whole = None
        self.view = WHOLE_MAP
        self.fit = self.layers = 0                          # numbers that change when what the map is fitted to, or its layers, do
        self.picture = self.answer = self.output = None     # the widgets
        self.checkboxes = None                              # the widget that has one for each layer, if it was asked for

    def show(self, layers, options, who):
        self.options = dict(self.options, **options)
        spec = build_layers_spec(layers, self.options, who)
        if self.checkboxes is not None:
            self.make_checkboxes(spec, who)
        whole = WholeMap(spec)
        self.layers += 1
        if self.whole is None or whole.extent != self.whole.extent:         # a map of somewhere else: all of it
            self.fit += 1
            self.view = WHOLE_MAP
        self.spec, self.whole = spec, whole
        spec["extent"] = whole.view_extent(self.view)

    def make_checkboxes(self, spec, who):
        """A checkbox for each layer that has a :label. One that was there before, by its label, stays as the user left it."""
        import ipywidgets as widgets
        before = {box.description: box.value for box in self.checkboxes.children}
        boxes = []
        for number, one in enumerate(spec["layers"]):
            if one["label"] is None:
                continue
            one["shown"] = before.get(one["label"], one["shown"])
            box = widgets.Checkbox(value=one["shown"], description=one["label"], indent=False, layout=widgets.Layout(width="auto"))
            box.observe(lambda change, number=number: self.switch(number, change["new"]), names="value")
            boxes.append(box)
        if not boxes:
            raise LispError("%s: :checkboxes has one for each layer that has a :label, and none has" % who)
        self.checkboxes.children = boxes

    def switch(self, number, shown):
        """Turns a layer on or off. What the map is fitted to, and the part of it that is seen, stay as they are."""
        self.spec["layers"][number]["shown"] = shown
        self.whole = WholeMap(dict(self.spec, extent=self.whole.extent))
        self.picture.children[0].value = self.svg()

    def svg(self):
        return map_svg(self.spec, self.whole, self.view, self.fit, self.layers)

    def moved(self, change):
        """The user has zoomed or panned: draws the part of the map that is seen now."""
        view, fit = typed_view(without_time(change["new"]))
        if fit != self.fit:                                 # (the map was changed in the meantime)
            return
        self.view = view
        self.spec["extent"] = self.whole.view_extent(view)
        self.picture.children[0].value = self.svg()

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
    """(clickable-map layers [:title t :width w :height h :legend #f :cities n :area places :insets #f :checkboxes #t :output out])
    -- a widget: a map of the
    layers, which map-layer makes, the first at the bottom. Clicking a place of a layer that has :click calls that function with
    the place's row; what it displays, and the widget or text it returns, are shown under the map until the next click. The map is
    fitted to the first layer, or to the places of :area: "all" the layers, a table or layer, or a list
    of them. The buttons beside it zoom, as a pinch does, and dragging moves it. :checkboxes #t puts one
    over the map for each layer that has a :label, to turn it on and off."""
    who = "clickable-map"
    widgets = _ipywidgets(who)
    options = keyword_options(options, WIDGET_OPTIONS, who)
    output = output_widget(options.pop("output", NIL), who)
    shown = ClickableMap({})
    if not is_off(options.pop("checkboxes", False)):
        shown.checkboxes = widgets.HBox(layout=widgets.Layout(flex_flow="row wrap", grid_gap="0 %dpx" % CHECKBOX_GAP))
    shown.show(layers, options, who)
    shown.picture = picture_widget(shown.svg(), shown.clicked, shown.tooltip)
    shown.picture.children += (hidden_text_box(widgets, VIEW_CLASS, shown.moved),)
    shown.answer = widgets.VBox()
    shown.output = output or widgets.Output()
    over_map = [shown.checkboxes] if shown.checkboxes else []
    under_map = [shown.answer] if output else [shown.answer, shown.output]
    box = widgets.VBox(children=over_map + [shown.picture] + under_map)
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
    shown.picture.children[0].value = shown.svg()
    return NIL


BUILTINS = {
    "map-layer": map_layer,
}
