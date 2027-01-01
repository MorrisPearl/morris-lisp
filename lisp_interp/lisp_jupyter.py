"""Output callbacks for running the interpreter in a Jupyter notebook, used
by lisp_kernel.py (the "morris_lisp" kernel -- see install_lisp_kernel.py):
charts are drawn inline with matplotlib, display-table shows a table (as
Markdown), display-markdown renders Markdown, display-html renders
HTML, display-svg draws an SVG picture, and display-widget draws a widget (see lisp_widgets.py). get_env() holds the one environment a kernel uses for its whole life.

The tastytrade-* and sofr-calibration-data builtins work here too: a
Jupyter kernel already has an asyncio event loop running, which
_run_async() in lisp_tastytrade.py handles."""
from __future__ import annotations

import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lisp_builtins import markdown_table, print_table
from lisp_runner import new_environment
from lisp_charts import chart_summary_text, draw_chart_on_axes
from lisp_map_zoom import ZOOM_SCRIPT
from lisp_pictures import CLICK_SCRIPT, is_clickable_picture

try:
    # Figure and FigureCanvasAgg rather than pyplot: pyplot's backend may be
    # an interactive one that opens a window and blocks the cell. Drawing
    # straight to a PNG works the same in every notebook.
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    _MATPLOTLIB_AVAILABLE = True
except ImportError:
    _MATPLOTLIB_AVAILABLE = False

try:
    from IPython.display import display as _ipy_display
    from IPython.display import Image as _ipy_image
    _IPYTHON_AVAILABLE = True
except ImportError:
    _IPYTHON_AVAILABLE = False


def _notebook_output(text):
    """display/newline/print -- plain stdout. Jupyter captures a cell's
    stdout automatically; no special handling needed."""
    print(text, end="")


def _print_chart_summary(spec):
    """The no-matplotlib fallback: the same one-line-per-series summary the
    console prints, so a notebook without matplotlib still gets SOME
    feedback from the plot- functions."""
    print(chart_summary_text(spec), end="")


def _notebook_plot(spec):
    """The plot- functions' charts, drawn inline, as a PNG image. Falls back to the
    console's text summary without matplotlib or IPython."""
    if not (_MATPLOTLIB_AVAILABLE and _IPYTHON_AVAILABLE):
        _print_chart_summary(spec)
        return
    fig = Figure(figsize=(spec.get("width") or 6, spec.get("height") or 4))     # plot-chart's :width, :height
    FigureCanvasAgg(fig)
    ax = fig.add_subplot(111)
    draw_chart_on_axes(fig, ax, spec)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
    _ipy_display(_ipy_image(data=buf.getvalue()))


# The Markdown of a table cannot say how it looks, but a notebook passes through the HTML around it. A <div> ends at a blank line, so the
# blank lines let the table in between be read as Markdown. The font stays the notebook's own; only its digits are made the same width.
TABULAR_DIGITS_BEGIN = '<div style="font-variant-numeric: tabular-nums">\n\n'
TABULAR_DIGITS_END = "\n\n</div>"


def _notebook_table(columns):
    """display-table -- shown as a Markdown table (numbers right-aligned, and every digit as wide as the others so that the
    digits of a column line up), or, without IPython, as the console's plain text table."""
    if _IPYTHON_AVAILABLE:
        from IPython.display import Markdown
        _ipy_display(Markdown(TABULAR_DIGITS_BEGIN + markdown_table(columns) + TABULAR_DIGITS_END))
    else:
        print_table(columns, lambda text: print(text, end=""))


# What a person needs, who works in a grid in a notebook, that JupyterLab does not do for them. Its keyboard shortcuts work on whatever has the
# keyboard when it is not a place to type in: a digit makes the cell a heading (1 to 6), m a Markdown cell, dd takes it away. A grid is not
# a place to type in, as far as JupyterLab knows (it is a canvas), so a key that the grid does not take, or that is typed when a button beside it has
# the keyboard, changes the cell instead, and the grid is gone. This script, which is sent with a widget that has a grid, tells JupyterLab that its
# shortcuts are not for what is typed in that widget: JupyterLab leaves out the shortcuts for a key typed at an element that has the attribute
# data-lm-suppress-shortcuts (on the element itself, that has the keyboard, not on one around it), so the script puts it on each element of such a widget when it
# takes the keyboard. It also gives the keyboard to a grid that is clicked in, if something else has it. It is run once in a page.
GRID_KEYBOARD_SCRIPT = """
(function () {
  if (window.morrisLispGrids) { return; }
  window.morrisLispGrids = true;
  function widgetOf(node) {                    // (the whole widget that a node is in, with its buttons: its outermost view)
    var widget = null;
    for (var up = node.closest && node.closest('.jupyter-widgets'); up; up = up.parentElement && up.parentElement.closest('.jupyter-widgets')) { widget = up; }
    return widget;
  }
  document.addEventListener('focusin', function (event) {
    var widget = widgetOf(event.target);
    if (widget && widget.querySelector('.lm-DataGrid')) { event.target.setAttribute('data-lm-suppress-shortcuts', 'true'); }
  }, true);
  document.addEventListener('mouseup', function (event) {
    var grid = event.target.closest && event.target.closest('.lm-DataGrid');
    if (grid && !grid.contains(document.activeElement)) { grid.querySelector('.lm-DataGrid-viewport').focus(); }
  }, true);
})();
"""


def _is_grid(widget):
    """Whether the widget is a grid (ipydatagrid's DataGrid)."""
    try:
        import ipydatagrid
    except ImportError:
        return False
    return isinstance(widget, ipydatagrid.DataGrid)


def _holds(widget, is_kind):
    """Whether the widget, or one of the widgets inside it, is of the kind that the function is_kind tells."""
    return is_kind(widget) or any(_holds(child, is_kind) for child in getattr(widget, "children", ()))


def _notebook_widget(widget):
    """display-widget -- the widget drawn in the output of the cell (an ipywidgets widget; the notebook's frontend
    draws it). One that has a grid is sent with GRID_KEYBOARD_SCRIPT, so that typing in the grid does not run the notebook's
    shortcuts, and one that has a clickable picture with CLICK_SCRIPT, which tells the kernel of the clicks -- and with the grid's
    too, and the one that zooms a map, since a click may bring up a grid or a map."""
    if _IPYTHON_AVAILABLE:
        from IPython.display import Javascript
        has_picture = _holds(widget, is_clickable_picture)
        if has_picture or _holds(widget, _is_grid):
            _ipy_display(Javascript(GRID_KEYBOARD_SCRIPT))
        if has_picture:
            _ipy_display(Javascript(CLICK_SCRIPT))
            _ipy_display(Javascript(ZOOM_SCRIPT))
    _ipy_display(widget)


def _notebook_markdown(text):
    """display-markdown -- rendered as Markdown (tables, headings, ...)
    via IPython.display.Markdown; plain text if IPython isn't available."""
    if _IPYTHON_AVAILABLE:
        from IPython.display import Markdown
        _ipy_display(Markdown(text))
    else:
        print(text)


def _notebook_html(text):
    """display-html -- rendered as HTML via IPython.display.HTML; the HTML
    source as text if IPython isn't available."""
    if _IPYTHON_AVAILABLE:
        from IPython.display import HTML
        _ipy_display(HTML(text))
    else:
        print(text)


def _notebook_svg(text):
    """display-svg -- the picture, by itself, via IPython.display.SVG (the
    output's type is image/svg+xml, so the notebook keeps it as a picture);
    the SVG as text if IPython isn't available."""
    if _IPYTHON_AVAILABLE:
        from IPython.display import SVG
        _ipy_display(SVG(text))
    else:
        print(text)


_env = None


def get_env():
    """The environment every cell of this kernel runs in, created (as
    lisp_runner.new_environment makes one) the first time it's needed. Restarting the kernel
    starts a new process, and so a new environment."""
    global _env
    if _env is None:
        _env = new_environment(output=_notebook_output, plot=_notebook_plot,
                               table=_notebook_table, markdown=_notebook_markdown,
                               html=_notebook_html, svg=_notebook_svg, widget=_notebook_widget)
    return _env
