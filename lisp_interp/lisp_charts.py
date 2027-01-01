"""Charts for the Lisp interpreter: the plot- builtins and save-chart.
The charts themselves are plot-chart, plot-histogram, and plot-panels, in
lisp_plot_chart.py, plot-map and plot-county-map, in lisp_maps.py, and
plot-map-layers and clickable-map, in lisp_map_layers.py.

A chart goes through two steps:
  1. A builder turns Lisp values into a plain-data "chart spec", a dict
     (no plotting library involved).
  2. Whoever receives the spec draws it: a Jupyter cell, or the console
     (which just prints a summary). A notebook and save-chart both draw
     with draw_chart_on_axes(), so the chart in the notebook and a saved
     image always match.

Only matplotlib is needed to draw or save a chart.
"""

from lisp_core import LispError, NIL
import lisp_map_layers
import lisp_maps
import lisp_plot_chart

try:
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.pyplot import rcParams
    from matplotlib.pyplot import get_cmap
    from cycler import cycler

    MATPLOTLIB_AVAILABLE = True

    rcParams['axes.prop_cycle'] = cycler(color=get_cmap('Pastel1').colors)

    rcParams['font.family'] = 'sans-serif'
    rcParams['font.sans-serif'] = ['Architects Daughter', 'Helvetica Neue', 'Arial', 'Helvetica', 'DejaVu Sans']


except ImportError:
    MATPLOTLIB_AVAILABLE = False


# ---------------------------------------------------------------------------
# Drawing a chart spec with matplotlib
# ---------------------------------------------------------------------------

def draw_chart_on_axes(fig, ax, spec):
    """Draw a chart spec onto a new Matplotlib Figure and its Axes:
    plot-chart's, plot-histogram's, and plot-panels' with lisp_plot_chart,
    plot-map's with lisp_maps, and plot-map-layers' with lisp_map_layers."""
    if spec.get("kind") == "map":
        lisp_maps.draw(fig, ax, spec)
    elif spec.get("kind") == "map-layers":
        lisp_map_layers.draw(fig, ax, spec)
    else:
        lisp_plot_chart.draw(fig, ax, spec)


def render_chart_to_file(spec, path, width=None, height=None, dpi=150):
    """Render a chart spec to a standalone image file (PNG, PDF, SVG, ...
    -- whatever matplotlib recognizes from the file extension). Uses a
    throwaway Figure, which is never shown on the screen.
    Its size, in inches, is width by height if they're given, or else the
    chart's own (plot-chart's :width and :height), or else 8 by 6."""
    if not MATPLOTLIB_AVAILABLE:
        raise LispError("save-chart: matplotlib is not installed (pip install matplotlib)")
    width = width or spec.get("width") or 8.0
    height = height or spec.get("height") or 6.0
    fig = Figure(figsize=(width, height), dpi=dpi)
    FigureCanvasAgg(fig)  # attach a headless (non-interactive) canvas
    ax = fig.add_subplot(111)
    draw_chart_on_axes(fig, ax, spec)
    try:
        fig.savefig(path)
    except Exception as e:
        raise LispError("save-chart: could not save %r: %s" % (path, e))


# ---------------------------------------------------------------------------
# The Lisp-callable chart builtins
# ---------------------------------------------------------------------------

def make_chart_builtins(plot):
    """The plot- and save-chart builtins for one environment. `plot` is
    that environment's callback: it receives each new chart spec and
    shows it (in a Jupyter cell, or as a console
    summary). The most recent spec is remembered so save-chart can render
    it to a file without being given the data again."""
    last_chart = {"spec": None}

    def show(spec):
        last_chart["spec"] = spec
        plot(spec)
        return NIL

    def plot_chart(series, *options):
        return show(lisp_plot_chart.build_plot_chart_spec(series, options))

    def plot_histogram(data, *options):
        return show(lisp_plot_chart.build_histogram_spec(data, options))

    def plot_panels(panels, *options):
        return show(lisp_plot_chart.build_panels_spec(panels, options))

    def plot_map(shapes, *options):
        return show(lisp_maps.build_map_spec(shapes, options))

    def plot_county_map(lists, *options):
        return show(lisp_maps.build_county_map_spec(lists, options))

    def plot_map_layers(layers, *options):
        return show(lisp_map_layers.build_layers_spec(layers, options, "plot-map-layers"))

    def clickable_map(layers, *options):                    # (a widget, which the cell shows; save-chart saves its map)
        widget = lisp_map_layers.clickable_map(layers, *options)
        last_chart["spec"] = lisp_map_layers.map_of(widget).spec
        return widget

    def clickable_map_set(widget, layers, *options):
        lisp_map_layers.clickable_map_set(widget, layers, *options)
        last_chart["spec"] = lisp_map_layers.map_of(widget).spec
        return NIL

    def save_chart(filename, width=NIL, height=NIL, dpi=150.0):
        if last_chart["spec"] is None:
            raise LispError("save-chart: no chart has been plotted yet (call plot-chart, "
                            "or another plot- function, first)")
        render_chart_to_file(last_chart["spec"], str(filename),
                             None if width is NIL else float(width), None if height is NIL else float(height),
                             int(dpi))
        return NIL

    return {
        "plot-chart": plot_chart,
        "plot-histogram": plot_histogram,
        "plot-panels": plot_panels,
        "plot-map": plot_map,
        "plot-county-map": plot_county_map,
        "plot-map-layers": plot_map_layers,
        "clickable-map": clickable_map,
        "clickable-map-set!": clickable_map_set,
        "save-chart": save_chart,
    }


def chart_summary_text(spec):
    """A plain-text description of a chart spec -- what the console and a
    notebook without matplotlib show instead of drawing the chart."""
    if spec.get("kind") == "map":
        return lisp_maps.summary_text(spec)
    if spec.get("kind") == "map-layers":
        return lisp_map_layers.summary_text(spec)
    return lisp_plot_chart.summary_text(spec)
