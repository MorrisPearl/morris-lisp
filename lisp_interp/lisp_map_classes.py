"""Colors for the kinds of things on a map, rather than along a scale: map-layer's :fill (lisp_map_layers.py) when its column holds
words, or with :categories or :classes.

  categories   each value has a color of its own: the bank that leads in a county, the kind of a road
  classes      numbers are put in a few classes, each with a color: a quarter of the counties in each, say

Either way, the result is a dictionary: colors, one for each value; entries, the (text, color) of each line of the legend; and the
legend's label, the column, and the format of its numbers."""

import math
from collections import Counter

import numpy as np

from lisp_core import LispError, LispVector, Pair, pairs_to_list, to_display_string
from lisp_maps import NO_DATA_COLOR, number_or_none
from lisp_plot_chart import formatted_number, is_missing, is_number, is_off, number_format, tick_text

try:
    import matplotlib
    import matplotlib.colors
except ImportError:
    matplotlib = None           # (checked before anything is drawn)

# The categories' colors: matplotlib's "tab20", strong ones first and then pale ones, without its two grays, since gray is what has
# no color of its own.
CATEGORY_COLORS = ["tab:blue", "tab:orange", "tab:green", "tab:red", "tab:purple", "tab:brown", "tab:pink", "tab:olive", "tab:cyan",
                   "#aec7e8", "#ffbb78", "#98df8a", "#ff9896", "#c5b0d5", "#c49c94", "#f7b6d2", "#dbdb8d", "#9edae5"]
CLASS_COLORS = "viridis"
OTHER_COLOR = "#a0a0a0"         # a category that isn't among those listed, or is too rare to have a color
FEW_COLORS = 20                 # a color map with no more colors than this is a list of them, not a scale
CLASS_METHODS = ["quantiles", "equal"]


def chosen_colors(option, count, who):
    """count colors, from :colors: a list of them, or the name of one of matplotlib's color maps."""
    if isinstance(option, (Pair, LispVector)):
        colors = [str(color) for color in (pairs_to_list(option) if isinstance(option, Pair) else option.items)]
        for color in colors:
            if not matplotlib.colors.is_color_like(color):
                raise LispError("%s: in :colors, %s isn't a color" % (who, color))
        if len(colors) < count:
            raise LispError("%s: :colors has %d colors, and %d are needed" % (who, len(colors), count))
        return colors[:count]
    if str(option) not in matplotlib.colormaps:
        raise LispError("%s: :colors is a list of colors, or one of matplotlib's color maps, such as \"viridis\", \"Blues\", or "
                        "\"Set2\", not %s" % (who, to_display_string(option)))
    color_map = matplotlib.colormaps[str(option)]
    if color_map.N <= FEW_COLORS:
        if color_map.N < count:
            raise LispError("%s: the color map %s has %d colors, and %d are needed" % (who, option, color_map.N, count))
        return [matplotlib.colors.to_hex(color_map(number)) for number in range(count)]
    along = np.linspace(0, 1, count) if count > 1 else [0.5]
    return [matplotlib.colors.to_hex(color_map(share)) for share in along]


def holds_words(values):
    """Whether a column is of categories, without being told so: it has values, and none is a number."""
    found = [value for value in values if not is_missing(value) and to_display_string(value) != ""]
    return bool(found) and not any(is_number(value) for value in found)


def category_text(value, value_format):
    """A category as the legend writes it, and by which two values are the same one: "" for a missing value."""
    if is_missing(value):
        return ""
    if is_number(value):
        return formatted_number(value, value_format) if value_format else tick_text(value)
    return to_display_string(value)


def listed_categories(option, value_format, who):
    """:categories as a list: (value as text, its color or None, what the legend calls it) of each. An element of it is a value, or
    (value color), or (value color words)."""
    listed = []
    for entry in pairs_to_list(option):
        parts = pairs_to_list(entry) if isinstance(entry, Pair) else [entry]
        if len(parts) > 3:
            raise LispError("%s: a category is a value, (value color), or (value color \"words for the legend\"), not %s"
                            % (who, to_display_string(entry)))
        text = category_text(parts[0], value_format)
        color = str(parts[1]) if len(parts) > 1 else None
        if color is not None and not matplotlib.colors.is_color_like(color):
            raise LispError("%s: in :categories, %s isn't a color" % (who, color))
        listed.append((text, color, str(parts[2]) if len(parts) > 2 else text))
    return listed


def found_categories(values, texts, most):
    """The categories in a column, in order: of numbers, or of the alphabet. If there are more than most, only the commonest."""
    counts = Counter(text for text in texts if text)
    order = {text: value if is_number(value) else text.casefold() for value, text in zip(values, texts) if text}
    if len({type(key) is str for key in order.values()}) > 1:           # (numbers and words: all as words)
        order = {text: text.casefold() for text in order}
    return sorted((text for text, _ in counts.most_common(most)), key=lambda text: order[text])


def category_colors(values, options, column, who):
    """A color for each value by what it is. options: map-layer's; :categories is #t, or a list of those to color."""
    value_format = number_format(options.get("format"), who, ":format")
    texts = [category_text(value, value_format) for value in values]
    wanted = options.get("categories", True)
    if isinstance(wanted, Pair):
        listed = listed_categories(wanted, value_format, who)
    elif wanted is True or is_off(wanted):                  # (#f: words are categories all the same)
        listed = [(text, None, text) for text in found_categories(values, texts, len(CATEGORY_COLORS))]
    else:
        raise LispError("%s: :categories is #t, or a list of them: values, or (value color)" % who)
    without_color = sum(1 for _, color, _ in listed if color is None)
    if "colors" in options:
        spare = iter(chosen_colors(options["colors"], without_color, who))
    else:
        taken = {matplotlib.colors.to_hex(color) for _, color, _ in listed if color is not None}
        spare = iter([color for color in CATEGORY_COLORS if matplotlib.colors.to_hex(color) not in taken])
    color_of, entries = {}, []
    for text, color, words in listed:
        color = color or next(spare, None)
        if color is None:
            raise LispError("%s: there are more categories than colors: list some of them in :categories, or give :colors" % who)
        color_of[text] = color
        entries.append((words, color))
    if any(text and text not in color_of for text in texts):
        entries.append(("other", OTHER_COLOR))
    return coloring([color_of.get(text, OTHER_COLOR) if text else NO_DATA_COLOR for text in texts], entries, options, column,
                    value_format)


def class_limits(numbers, count, method):
    """The limits between count classes of the numbers (an array), rounded so that they can be read: each to a tenth of the way to
    the next one, or finer. There are fewer classes if many of the numbers are the same."""
    low, high = numbers.min(), numbers.max()
    shares = np.linspace(0, 1, count + 1)
    edges = np.unique(np.quantile(numbers, shares) if method == "quantiles" else low + shares * (high - low))
    limits = []
    for number in range(1, len(edges) - 1):
        gap = min(edges[number] - edges[number - 1], edges[number + 1] - edges[number])
        limits.append(round(float(edges[number]), 1 - math.floor(math.log10(gap))))
    return limits


def class_colors(values, options, column, who):
    """A color for each number by the class it is in. options: map-layer's; :classes is how many, or a list of the limits between
    them, and :class-method how to find the limits."""
    value_format = number_format(options.get("format"), who, ":format")
    method = str(options.get("class-method", CLASS_METHODS[0]))
    if method not in CLASS_METHODS:
        raise LispError("%s: :class-method is %s" % (who, " or ".join('"%s"' % one for one in CLASS_METHODS)))
    numbers = [number_or_none(value) for value in values]
    there = np.array([number for number in numbers if number is not None])
    wanted = options["classes"]
    if isinstance(wanted, Pair):
        limits = [number_or_none(limit) for limit in pairs_to_list(wanted)]
        if None in limits or limits != sorted(set(limits)):
            raise LispError("%s: :classes is how many, or the limits between them, numbers from the smallest up" % who)
    elif is_number(wanted) and wanted >= 2 and wanted == int(wanted):
        limits = class_limits(there, int(wanted), method) if len(there) else []
    else:
        raise LispError("%s: :classes is how many, 2 or more, or a list of the limits between them" % who)
    colors = chosen_colors(options.get("colors", CLASS_COLORS), len(limits) + 1, who)

    written = [formatted_number(limit, value_format) if value_format else tick_text(limit) for limit in limits]
    if written:
        words = ["under " + written[0]] + ["%s to %s" % pair for pair in zip(written, written[1:])] + [written[-1] + " or more"]
    else:                                                   # (all the numbers are the same, or there are none)
        words = [category_text(there[0], value_format)] if len(there) else []
    # (a number that is just a limit is in the class above it)
    row_colors = [NO_DATA_COLOR if number is None else colors[int(np.searchsorted(limits, number, side="right"))] for number in numbers]
    return coloring(row_colors, list(zip(words, colors)), options, column, value_format)


def coloring(colors, entries, options, column, value_format):
    if NO_DATA_COLOR in colors:
        entries = entries + [("no data", NO_DATA_COLOR)]
    return {"colors": colors, "entries": entries, "label": str(options.get("fill-label", column)), "column": column,
            "format": value_format}


def in_kinds(values, options):
    """Whether :fill's column is to be colored by kinds, which is what this file does, rather than along a scale with a color bar."""
    asked = [name for name in ("categories", "classes") if name in options and not is_off(options[name])]
    return bool(asked) or holds_words(values)


def colors_by_kind(values, options, column, who):
    """The coloring of a :fill column that in_kinds is true of."""
    if "classes" in options and "categories" in options:
        raise LispError("%s: give :categories or :classes, not both" % who)
    for name in ("log", "fill-min", "fill-max"):
        if not is_off(options.get(name, False)):
            raise LispError("%s: :%s is for a color bar, and %s is colored by categories or classes" % (who, name, column))
    if "classes" not in options:
        return category_colors(values, options, column, who)
    if holds_words(values):
        raise LispError("%s: :classes are of numbers, and %s has none" % (who, column))
    return class_colors(values, options, column, who)
