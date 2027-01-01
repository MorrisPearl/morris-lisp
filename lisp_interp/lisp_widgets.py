"""Widgets for the Jupyter notebook (the morris_lisp kernel): sliders, buttons, drop-down lists and the rest of
ipywidgets, and ipydatagrid's editable grid for a table.

A widget is a Python object that the notebook draws and the user works with the mouse and keyboard. The functions here
make a widget (make-widget), read and change what it holds (widget-get, widget-set!), and call a Lisp function when it
changes or is clicked (widget-on-change, widget-on-click); display-widget shows one. A table is edited with table-grid, which
makes a grid of it that the user can type into, and grid-table, which gives back the table with the edits. The Lisp side,
with examples, is "Widgets" in lisp_interpreter_reference.md.

Widgets work without a notebook (they are made and changed as usual, and call their functions), but only a notebook
can show one, so display-widget is given to the environment by lisp_jupyter.py and is an error anywhere else.

A callback is run by Python when the widget changes: an error in it is reported where its output goes (the Output widget
it is given, if it is given one) and doesn't stop anything. Lisp values become Python ones on the way in (a string is a str, a
list a list, '() None, a symbol or a keyword its name, a hash table a dict), and the other way on the way out.
"""

import base64
import contextlib
import datetime
import difflib
import html

import numpy as np

from lisp_core import (
    Keyword, LispAbort, LispDate, LispError, LispHashTable, LispString, LispVector, NIL, Pair, Procedure, Symbol,
    _brief, _date_from_pydate, _lisp_scalar, apply_proc, format_error_report, is_true, keyword_options, list_to_pairs,
    pairs_to_list, parse_date_text,
)
from lisp_tables import column_values, drawing_part_of, make_table_value, table_columns

SLIDER_PRELOAD_LIMIT = 50      # column-slider draws every value ahead of time when there are no more than this
SLIDER_WIDTH = "400px"         # column-slider's
GRID_ROWS_SHOWN = 15           # a grid is this many rows tall at most (it scrolls), unless it is given a :layout
GRID_CHARACTER_WIDTH = 8       # pixels that a character of the text of a grid takes (a little more than it does)
GRID_COLUMN_PADDING = 24       # pixels of room around the widest text of a column
GRID_ROWS_MEASURED = 1000      # the rows whose text is measured to make the columns wide enough
EDIT_ROWS_LIMIT = 100_000       # table-grid sends the whole table to the browser: more rows than this is a mistake


# ---------------------------------------------------------------------------
# The packages, which are imported when they are first needed
# ---------------------------------------------------------------------------

def _ipywidgets(who):
    try:
        import ipywidgets
    except ImportError:
        raise LispError("%s: this needs the ipywidgets package (pip install ipywidgets)" % who)
    return ipywidgets


def _datagrid(who):
    try:
        import ipydatagrid
        import pandas
    except ImportError:
        raise LispError("%s: this needs the ipydatagrid package (pip install ipydatagrid)" % who)
    return ipydatagrid, pandas


# ---------------------------------------------------------------------------
# Lisp values and Python values
# ---------------------------------------------------------------------------

def to_python(x):
    """A Lisp value as the Python value a widget takes."""
    if isinstance(x, Keyword):
        return str(x)[1:]
    if isinstance(x, (LispString, Symbol)):
        return str(x)
    if x is NIL:
        return None
    if isinstance(x, Pair):
        return [to_python(item) for item in pairs_to_list(x)]
    if isinstance(x, LispVector):
        return [to_python(_lisp_scalar(item)) for item in x.items]
    if isinstance(x, LispHashTable):
        return {str(key): to_python(value) for key, value in x.table.items()}
    if isinstance(x, LispDate):
        return x.date.isoformat()
    return x


def to_lisp(x):
    """A Python value from a widget as a Lisp value."""
    if x is None:
        return NIL
    if isinstance(x, str):
        return LispString(x)
    if isinstance(x, np.generic):
        return to_lisp(x.item())
    if isinstance(x, (list, tuple)):
        return list_to_pairs([to_lisp(item) for item in x])
    if isinstance(x, dict):
        table = LispHashTable()
        table.table.update((LispString(str(key)), to_lisp(value)) for key, value in x.items())
        return table
    if isinstance(x, datetime.date) and not isinstance(x, datetime.datetime):
        return _date_from_pydate(x)
    return x


def trait_name(name, who):
    """A widget's attribute as Python names it, from how Lisp writes it: button-style, :button-style or "button_style"."""
    if not isinstance(name, (LispString, Symbol)):
        raise LispError("%s: a widget's attribute is named by a string, such as \"value\", not %s" % (who, _brief(name)))
    return str(name).lstrip(":").replace("-", "_")


def setting_for(trait, value):
    """The Python value to give a widget's trait for a Lisp value: '() is None where the trait allows it, and an empty
    list where it does not (the children of a box), or where None is allowed but means nothing (the options of a menu)."""
    python = to_python(value)
    if python is None and (trait.name == "options" or not getattr(trait, "allow_none", False)):
        return []
    return python


def _public_trait_names(widget_class):
    return sorted(name for name in widget_class.class_trait_names() if not name.startswith("_"))


def check_trait_name(widget_class, name, who):
    traits = widget_class.class_traits()
    if name not in traits or name.startswith("_"):
        close = difflib.get_close_matches(name, _public_trait_names(widget_class), n=4)
        hint = "; did you mean %s?" % ", ".join(close) if close else ""
        raise LispError("%s: a %s has no attribute %s%s" % (who, widget_class.__name__, name, hint))
    return traits[name]


def keyword_settings(arguments, who):
    """The :name value pairs that follow a widget's class, as a list of (Python name, Lisp value)."""
    if len(arguments) % 2:
        raise LispError("%s: after the class come :name value pairs, such as :value 5" % who)
    settings = []
    for key, value in zip(arguments[::2], arguments[1::2]):
        if not isinstance(key, Keyword):
            raise LispError("%s: expected a keyword such as :value, not %s" % (who, _brief(key)))
        settings.append((trait_name(key, who), value))
    return settings


def build_widget(widget_class, settings, who):
    """A widget of this class with these (Python name, Lisp value) settings."""
    from traitlets import TraitError
    traits = {name: setting_for(check_trait_name(widget_class, name, who), value) for name, value in settings}
    try:
        return widget_class(**traits)
    except TraitError as e:
        raise LispError("%s: %s" % (who, e))
    except (TypeError, ValueError) as e:
        raise LispError("%s: %s" % (who, e))


def is_widget(x):
    try:
        import ipywidgets
    except ImportError:
        return False
    return isinstance(x, ipywidgets.Widget)


def check_widget(x, who):
    if not is_widget(x):
        raise LispError("%s: expected a widget (see make-widget), not %s" % (who, _brief(x)))
    return x


# ---------------------------------------------------------------------------
# Making, reading, and changing widgets
# ---------------------------------------------------------------------------

def make_widget(class_name, *arguments):
    """(make-widget "IntSlider" :min 0 :max 10 :value 5) -- a widget of one of ipywidgets' classes, with the attributes
    given by keyword (button-style is button_style). A list gives a list (the :children of a box), a hash table a dict."""
    widgets = _ipywidgets("make-widget")
    name = str(class_name)
    widget_class = getattr(widgets, name, None)
    if not (isinstance(widget_class, type) and issubclass(widget_class, widgets.Widget)):
        names = [n for n in dir(widgets) if isinstance(getattr(widgets, n), type)
                 and issubclass(getattr(widgets, n), widgets.Widget)]
        close = difflib.get_close_matches(name, names, n=4)
        hint = "; did you mean %s?" % ", ".join(close) if close else ""
        raise LispError("make-widget: ipywidgets has no widget class %s%s" % (name, hint))
    return build_widget(widget_class, keyword_settings(arguments, "make-widget"), "make-widget")


def widget_get(widget, name):
    """(widget-get w "value") -- what the widget holds in that attribute: a slider's value, a box's children, ..."""
    check_widget(widget, "widget-get")
    python = trait_name(name, "widget-get")
    check_trait_name(type(widget), python, "widget-get")
    return to_lisp(getattr(widget, python))


def widget_set(widget, name, value):
    """(widget-set! w "value" 7) -- changes an attribute; the notebook shows the change, and a function given to
    widget-on-change for it is called."""
    check_widget(widget, "widget-set!")
    python = trait_name(name, "widget-set!")
    trait = check_trait_name(type(widget), python, "widget-set!")
    from traitlets import TraitError
    try:
        setattr(widget, python, setting_for(trait, value))
    except (TraitError, TypeError, ValueError) as e:
        raise LispError("widget-set!: %s" % e)
    return NIL


def widget_tag(widget):
    """(widget-tag w) -- the value attached to the widget by widget-set-tag!, or '() if there is none."""
    return getattr(check_widget(widget, "widget-tag"), "_lisp_tag", NIL)


def widget_set_tag(widget, value):
    """(widget-set-tag! w value) -- attaches any Lisp value to the widget, for a function that is given the widget to find
    what it needs (the fields of a panel, say). The notebook never sees it."""
    check_widget(widget, "widget-set-tag!")._lisp_tag = value
    return NIL


def widget_close(widget):
    """(widget-close w) -- takes the widget off the notebook's page."""
    check_widget(widget, "widget-close").close()
    return NIL


def widget_link(source, source_name, target, target_name):
    """(widget-link a "value" b "value") -- keeps two widgets' attributes the same, in the browser: moving one slider moves
    the other. Returns the link."""
    widgets = _ipywidgets("widget-link")
    pairs = []
    for widget, name in ((source, source_name), (target, target_name)):
        check_widget(widget, "widget-link")
        python = trait_name(name, "widget-link")
        check_trait_name(type(widget), python, "widget-link")
        pairs.append((widget, python))
    return widgets.jslink(*pairs)


# ---------------------------------------------------------------------------
# Callbacks
# ---------------------------------------------------------------------------

def output_widget(output, who):
    """The Output widget a :output option names, or None if there is none."""
    if output is NIL or output is False:
        return None
    widgets = _ipywidgets(who)
    if not isinstance(output, widgets.Output):
        raise LispError("%s: :output is an Output widget, (make-widget \"Output\"), not %s" % (who, _brief(output)))
    return output


def callback_options(options, who, allowed=("output",)):
    """The :output and :context options of a function that registers a callback, as a dict: "output" is the Output widget
    (or None) and, if :context was given, "context" is the value it was given."""
    if len(options) % 2:
        raise LispError("%s: after the function come :name value pairs; the options are %s"
                        % (who, ", ".join(":" + name for name in allowed)))
    found = {"output": None}
    for key, value in zip(options[::2], options[1::2]):
        name = str(key)[1:] if isinstance(key, Keyword) else None
        if name not in allowed:
            raise LispError("%s: %s isn't an option -- the options are %s"
                            % (who, _brief(key), ", ".join(":" + name for name in allowed)))
        found[name] = output_widget(value, who) if name == "output" else value
    return found


def check_function(function, what=""):
    """An error if function isn't one; what, if given, says what it was for."""
    if not (callable(function) or isinstance(function, Procedure)):
        raise LispError("%sexpected a function to call, not %s" % (what + " " if what else "", _brief(function)))


def callback(function, options, convert):
    """The Python function that calls a Lisp one: with the arguments that convert makes of those it is given (or not at all, if
    it gives None), and the :context option's value after them, if there is one. What the Lisp function displays, and the report
    of an error in it, go to the Output widget of the options, if there is one."""
    check_function(function)
    output = options["output"]

    def call(*arguments):
        with (output if output is not None else contextlib.nullcontext()):
            try:
                converted = convert(*arguments)
                if converted is not None:
                    apply_proc(function, converted + ([options["context"]] if "context" in options else []))
            except LispAbort:
                print("Aborted")
            except Exception as e:
                print(format_error_report(e), end="")
    return call


def widget_on_change(widget, name, function, *options):
    """(widget-on-change w "value" f [:output out] [:context x]) -- calls (f new-value) when the attribute changes, whether the
    user changed it or widget-set! did; with :context x, x is a second argument."""
    check_widget(widget, "widget-on-change")
    python = trait_name(name, "widget-on-change")
    check_trait_name(type(widget), python, "widget-on-change")
    run = callback(function, callback_options(options, "widget-on-change", ("output", "context")), lambda change: [to_lisp(change["new"])])
    widget.observe(run, names=python)
    return NIL


def widget_on_click(button, function, *options):
    """(widget-on-click button f [:output out] [:context x]) -- calls (f) each time the button is clicked; with :context x, calls
    (f x)."""
    check_widget(button, "widget-on-click")
    if not hasattr(button, "on_click"):
        raise LispError("widget-on-click: a %s has no click; a Button does" % type(button).__name__)
    run = callback(function, callback_options(options, "widget-on-click", ("output", "context")), lambda *_: [])
    button.on_click(run)
    return NIL


def widget_capture(output, thunk):
    """(widget-capture out thunk) -- calls (thunk) with what it displays going into the Output widget (display, display-table,
    plots), and returns its value."""
    out = output_widget(output, "widget-capture")
    if out is None:
        raise LispError("widget-capture: expected an Output widget, (make-widget \"Output\")")
    with out:
        return apply_proc(thunk, [])


def widget_clear(output):
    """(widget-clear out) -- empties an Output widget."""
    out = output_widget(output, "widget-clear")
    if out is None:
        raise LispError("widget-clear: expected an Output widget, (make-widget \"Output\")")
    out.clear_output()
    return NIL


# ---------------------------------------------------------------------------
# A slider over the values of a table's column
# ---------------------------------------------------------------------------
#
# What is drawn for each value is kept (the outputs themselves, caught in the kernel), so moving the slider to a value
# drawn before only swaps what one Output widget shows, which is fast enough to follow the slider as it is dragged.

def slider_values(vector, who):
    """The column's distinct values in order (numbers, dates, or text), leaving out missing ones."""
    found = {}
    for x in column_values(vector):
        if x is None or x is NIL or (isinstance(x, float) and x != x):
            continue
        key = x.date if isinstance(x, LispDate) else x
        found[key] = x
    if not found:
        raise LispError("%s: the column has no values" % who)
    try:
        return [found[key] for key in sorted(found)]
    except TypeError:
        raise LispError("%s: the column's values can't be put in order (they are of different kinds)" % who)


def slider_label(value):
    """A value as the slider writes it: a year stored as 2012.0 is "2012"."""
    if isinstance(value, LispDate):
        return value.date.isoformat()
    if isinstance(value, (float, np.floating)) and float(value).is_integer():
        return str(int(value))
    return str(value)


def current_value_html(description, label):
    """What is written above a slider: what it is of, and the value it is at."""
    return "%s: <b>%s</b>" % (html.escape(description), html.escape(label))


def rows_with_value(table, column, value, who):
    """The rows of the table whose column is value, as a table."""
    columns = table_columns(table, who)
    mask = np.array([x == value for x in column_values(dict(columns)[column])], dtype=bool)
    return make_table_value([(name, LispVector(vector.items[mask])) for name, vector in columns])


def drawn_outputs(draw, table, rows, value):
    """What (draw rows value) prints and displays, as the outputs of an Output widget. An error in it is one of them."""
    from IPython.utils.capture import capture_output

    with capture_output() as captured, drawing_part_of(table):
        try:
            apply_proc(draw, [rows, value])
        except LispAbort:
            print("Aborted")
        except Exception as e:
            print(format_error_report(e), end="")
    outputs = []
    if captured.stdout:
        outputs.append({"output_type": "stream", "name": "stdout", "text": captured.stdout})
    for shown in captured.outputs:
        data = {kind: base64.b64encode(content).decode("ascii") if isinstance(content, bytes) else content
                for kind, content in shown.data.items()}
        outputs.append({"output_type": "display_data", "data": data, "metadata": shown.metadata or {}})
    return tuple(outputs)


def column_slider(table, column, draw, *options):
    """(column-slider table column draw [:value v :description s :preload #f]) -- a slider over the distinct values of
    the table's column, in order -- the lowest at its left end and the highest at its right, with the value it is at
    above it -- and below it what (draw rows value) shows for the rows that have the value the slider
    is at. draw is a function of those rows (a table) and the value; it can plot, display, and print. Every value is
    drawn when the slider is made, so that the picture follows the slider as it is dragged; with :preload #f (the
    default for more than 50 values) each is drawn the first time the slider comes to it. :value is where it starts (the first value,
    without it). A map of a :data table drawn inside has its color scale from the whole table's column. The result is a
    widget: display-widget shows it, as does a cell whose value it is."""
    who = "column-slider"
    widgets = _ipywidgets(who)
    options = keyword_options(options, ["value", "description", "preload"], who)
    name = str(column)
    columns = dict(table_columns(table, who))
    if name not in columns:
        raise LispError("%s: the table has no column %s (it has %s)" % (who, name, ", ".join(columns)))
    if not (callable(draw) or isinstance(draw, Procedure)):
        raise LispError("%s: draw is a function, (lambda (rows value) ...), not %s" % (who, _brief(draw)))
    values = slider_values(columns[name], who)
    labels = [slider_label(value) for value in values]
    start = 0
    if options.get("value") is not None:
        wanted = slider_label(options["value"])
        if wanted not in labels:
            raise LispError("%s: :value %s isn't one of the column's values" % (who, wanted))
        start = labels.index(wanted)

    drawn = {}                      # place in values -> the outputs for that value
    out = widgets.Output()

    def outputs_at(place):
        if place not in drawn:
            drawn[place] = drawn_outputs(draw, table, rows_with_value(table, name, values[place], who), values[place])
        return drawn[place]

    if is_true(options.get("preload", len(values) <= SLIDER_PRELOAD_LIMIT)):
        for place in range(len(values)):
            outputs_at(place)
    out.outputs = outputs_at(start)

    # the lowest value, the slider, and the highest value in a row, and above it the column's name and the value it is at
    slider = widgets.SelectionSlider(options=[(label, place) for place, label in enumerate(labels)], value=start,
                                     readout=False, continuous_update=True,
                                     layout=widgets.Layout(width=SLIDER_WIDTH))
    description = str(options.get("description", name))
    current = widgets.HTML(value=current_value_html(description, labels[start]))
    row = widgets.HBox([widgets.Label(labels[0]), slider, widgets.Label(labels[-1])])
    above = widgets.VBox([current, row], layout=widgets.Layout(align_items="center", width="max-content"))

    def show(change):
        current.value = current_value_html(description, labels[change["new"]])
        out.outputs = outputs_at(change["new"])

    slider.observe(show, names="value")
    return widgets.VBox([above, out])


# ---------------------------------------------------------------------------
# A table in a grid
# ---------------------------------------------------------------------------
#
# A table becomes a pandas DataFrame for ipydatagrid's DataGrid. The grid keeps a copy of the frame as it was made (the
# baseline), so that grid-table can give back the table with only the cells the user changed made new: a cell that was not
# changed keeps the value it had, to the last bit, however the grid shows it.

def column_kind(vector):
    """How a column's cells are read back: "float", "int", "date", "number" (numbers in a column of Lisp objects), or "text"."""
    dtype = vector.items.dtype
    if np.issubdtype(dtype, np.floating):
        return "float"
    if np.issubdtype(dtype, np.integer):
        return "int"
    present = [x for x in vector.items if x is not None and x is not NIL]
    if present and all(isinstance(x, LispDate) for x in present):
        return "date"
    if present and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in present):
        return "number"
    return "text"


def grid_column(vector, kind):
    """A column's values for the grid: numbers as float64 or int64 (a float32 as the number it was written as, 0.1 and not
    0.10000000149), dates as YYYY-MM-DD, and anything else as text, a missing value as an empty cell."""
    items = vector.items
    if kind == "float":
        return items.astype(str).astype(np.float64)
    if kind == "int":
        return items.astype(np.int64)
    if kind == "number":
        return np.array([np.nan if x is None or x is NIL else x for x in column_values(vector)], dtype=np.float64)
    cells = []
    for x in column_values(vector):
        if x is None or x is NIL:
            cells.append("")
        elif isinstance(x, LispDate):
            cells.append(x.date.isoformat())
        else:
            cells.append(str(x))
    return np.array(cells, dtype=object)


def table_to_frame(table, who):
    """A table as a pandas DataFrame, and how each column is read back. Returns (frame, kinds)."""
    _, pandas = _datagrid(who)
    columns = table_columns(table, who)
    if not columns:
        raise LispError("%s: the table has no columns" % who)
    kinds = {name: column_kind(vector) for name, vector in columns}
    frame = pandas.DataFrame({name: grid_column(vector, kinds[name]) for name, vector in columns})
    frame.index.name = "row"            # (the grid's heading for the row numbers, which it would call "key")
    return frame, kinds


def read_cell(value, kind, column, row):
    """What a cell of the grid holds, as the Lisp value for a column of this kind. A cell that can't be read as one is an
    error that says which."""
    missing = value is None or (isinstance(value, float) and value != value)
    where = "column %s, row %d" % (column, row)
    if kind in ("float", "number"):
        if missing:
            return float("nan")
        try:
            return float(value)
        except (TypeError, ValueError):
            raise LispError("grid-table: %s: %s is not a number" % (where, _brief(value)))
    if kind == "int":
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise LispError("grid-table: %s: %s is not a whole number" % (where, _brief(value)))
        if number != int(number):
            raise LispError("grid-table: %s: %s is not a whole number" % (where, _brief(value)))
        return int(number)
    if kind == "date":
        if missing or str(value) == "":
            return NIL
        date = parse_date_text(str(value).strip())
        if date is None:
            raise LispError("grid-table: %s: %s is not a date written YYYY-MM-DD" % (where, _brief(value)))
        return date
    return NIL if missing else LispString(str(value))


def table_from_frame(table, baseline, current, kinds, who):
    """The table, with the cells where the frame `current` differs from `baseline` made new."""
    columns = table_columns(table, who)
    if list(current.columns) != list(baseline.columns) or len(current) != len(baseline):
        raise LispError("%s: the grid no longer has the table's columns and rows" % who)
    made = []
    for name, vector in columns:
        before, now = baseline[name].reset_index(drop=True), current[name].reset_index(drop=True)
        changed = ~((now == before) | (now.isna() & before.isna())).to_numpy()
        if not changed.any():
            made.append((name, vector))
            continue
        items = vector.items.copy()
        if items.dtype == LispVector.BOOL_INT_DTYPE:          # (a column of 0s and 1s is stored in the smallest integers, which cannot hold what is typed)
            items = items.astype(LispVector.INT_DTYPE)
        for place in np.flatnonzero(changed):
            value = read_cell(now.iloc[place], kinds[name], name, int(place))
            try:
                items[place] = value
            except OverflowError:
                raise LispError("grid-table: column %s, row %d: %s is too big for the column" % (name, place, value))
        made.append((name, LispVector(items)))
    return make_table_value(made)


# How a column of a grid is drawn. A bar-renderer draws each number of a column as a bar, as long as the number is of the biggest in the column, or of
# :max, so that all the cells of a column have one scale; an html-renderer draws a cell that holds HTML (a sparkline, from `sparklines`, is an
# <svg>). table-grid is given them with :renderers, a list of (column renderer).

class GridRenderer:
    """What bar-renderer and html-renderer make: how one column of a grid is drawn. kind is "bar" or "html"."""

    def __init__(self, kind, **options):
        self.kind = kind
        self.options = options

    def __repr__(self):
        return "#<%s-renderer%s>" % (self.kind, "".join(" %s=%s" % item for item in self.options.items() if item[1] is not None))


GRID_BAR_WIDTH = 140            # pixels wide, to begin with, a column of bars
GRID_HTML_WIDTH = 120           # and a column of cells of HTML


def renderer_options(arguments, who, allowed):
    """The :name value options of bar-renderer or html-renderer, as a dict of Python names; an error that says which are allowed for a name that is not."""
    if len(arguments) % 2:
        raise LispError("%s: after the function come :name value pairs, the options being %s" % (who, ", ".join(":" + name for name in allowed)))
    found = {}
    for key, value in zip(arguments[::2], arguments[1::2]):
        name = trait_name(key, who) if isinstance(key, Keyword) else None
        if name not in allowed:
            raise LispError("%s: %s isn't an option -- the options are %s" % (who, _brief(key), ", ".join(":" + n.replace("_", "-") for n in allowed)))
        found[name] = None if value is NIL else value
    return found


def bar_renderer(*arguments):
    """(bar-renderer [:max m] [:color c] [:show-text #f] [:width pixels]) -- draws the numbers of a column of a grid as horizontal bars (with the number on
    them, unless :show-text is #f), the longest as long as the cell, and the others in proportion: a number of :max is the full length, or, if
    there is none, the biggest in the column, so that every cell has one scale. :color is a color name or #rrggbb; :width the width of the column."""
    options = renderer_options(arguments, "bar-renderer", ("max", "color", "show_text", "width"))
    maximum = options.get("max")
    if maximum is not None and not (isinstance(maximum, (int, float)) and not isinstance(maximum, bool) and maximum > 0):
        raise LispError("bar-renderer: :max is a number above 0, not %s" % _brief(maximum))
    return GridRenderer("bar", **{"max": maximum, "color": str(options.get("color") or "#4682b4"),
                                  "show_text": is_true(options.get("show_text", True)), "width": options.get("width") or GRID_BAR_WIDTH})


def html_renderer(*arguments):
    """(html-renderer [:width pixels]) -- draws a column of a grid whose cells are HTML text, such as the <svg> that `sparklines` makes."""
    options = renderer_options(arguments, "html-renderer", ("width",))
    return GridRenderer("html", width=options.get("width") or GRID_HTML_WIDTH)


def renderer_columns(arguments, frame):
    """The :renderers of table-grid, a list of (column renderer), as a list of (column name, GridRenderer): an error that says what is wrong with one."""
    found = []
    for entry in pairs_to_list(arguments):
        parts = pairs_to_list(entry) if isinstance(entry, Pair) else []
        if len(parts) != 2 or not isinstance(parts[1], GridRenderer):
            raise LispError("table-grid: :renderers is a list of (column renderer), the renderer made by bar-renderer or html-renderer, not %s" % _brief(entry))
        name = str(parts[0])
        if name not in frame.columns:
            raise LispError("table-grid: :renderers: the table has no column %s (it has %s)" % (name, ", ".join(str(c) for c in frame.columns)))
        if parts[1].kind == "bar" and frame[name].dtype.kind not in "if":
            raise LispError("table-grid: :renderers: a bar-renderer draws numbers, and the column %s is not a column of numbers" % name)
        found.append((name, parts[1]))
    return found


def build_renderers(ipydatagrid, specs, frame):
    """The ipydatagrid renderers (a dict by column name) that these (column name, GridRenderer) make of the columns of the frame, and the width of each column.
    A bar-renderer without a :max has the biggest number in its column as its."""
    renderers, widths = {}, {}
    for name, spec in specs:
        widths[name] = spec.options["width"]
        if spec.kind == "html":
            renderers[name] = ipydatagrid.HtmlRenderer()
            continue
        maximum = spec.options["max"]
        if maximum is None:
            biggest = float(np.nanmax(frame[name].to_numpy(dtype=float))) if len(frame) else 0.0
            maximum = biggest if biggest > 0 else 1.0
        renderers[name] = ipydatagrid.BarRenderer(bar_value=ipydatagrid.Expr("cell.value / %r" % float(maximum)),
                                                  bar_color=spec.options["color"], show_text=spec.options["show_text"],
                                                  horizontal_alignment="left")
    return renderers, widths


def table_grid(table, *arguments):
    """(table-grid table [:editable #t] [:renderers ((column renderer) ...)] [:name value ...]) -- a grid of the table, which the user can edit with the
    keyboard and mouse (ipydatagrid's DataGrid, with its attributes as keywords). :renderers says how to draw a column: with bars, or as HTML."""
    ipydatagrid, _ = _datagrid("table-grid")
    columns = table_columns(table, "table-grid")
    rows = len(columns[0][1].items) if columns else 0
    if rows > EDIT_ROWS_LIMIT:
        raise LispError("table-grid: %s rows is more than a grid can carry to the browser (%s); show some of them "
                        "(table-head, table-filter)" % (format(rows, ","), format(EDIT_ROWS_LIMIT, ",")))
    settings = keyword_settings(arguments, "table-grid")
    renderer_argument = next((value for name, value in settings if name == "renderers"), NIL)
    settings = [(name, value) for name, value in settings if name != "renderers"]
    given = dict(settings)
    if "editable" not in given:                                               # (the usual choice, unless given)
        settings.append(("editable", True))
    fitted_by_us = "auto_fit_columns" not in given and "column_widths" not in given
    sizes = None                        # (the sizes that make the height, if the grid is to be as tall as its rows)
    if "layout" not in given:
        sizes = (given.get("base_row_size", 20), given.get("base_column_header_size", 20))
        settings.append(("layout", _ipywidgets("table-grid").Layout(height=height_for_rows(rows, *sizes))))
    frame, kinds = table_to_frame(table, "table-grid")
    specs = renderer_columns(renderer_argument, frame)
    renderers, renderer_widths = build_renderers(ipydatagrid, specs, frame)
    if fitted_by_us:        # (the grid's own fit is to the headings, and cuts off a cell that is longer: the columns are as wide as their text)
        settings += [("auto_fit_columns", False), ("column_widths", column_widths_for(frame, renderer_widths))]
    grid = _grid_of(ipydatagrid, frame, settings)
    grid._lisp_renderer_specs = specs
    if renderers:
        grid.renderers = renderers
    grid._lisp_table = table
    grid._lisp_baseline = frame.copy()
    grid._lisp_kinds = kinds
    grid._lisp_sizes = sizes
    grid._lisp_fitted = fitted_by_us
    return grid


def column_widths_for(frame, fixed=None):
    """The width in pixels of each column of the frame that shows all of its heading and of its cells (those of the first rows), or, for a column
    in `fixed`, that (the width of a column of bars or of HTML, whose text is not what is seen)."""
    widths = dict(fixed or {})
    for name in frame.columns:
        if name in widths:
            continue
        texts = [str(name)] + [str(value) for value in frame[name].iloc[:GRID_ROWS_MEASURED]]
        widths[name] = max(len(text) for text in texts) * GRID_CHARACTER_WIDTH + GRID_COLUMN_PADDING
    return widths


def height_for_rows(rows, row_size, header_size):
    """The height of a grid of this many rows: tall enough for them (up to GRID_ROWS_SHOWN of them), and the scroll bar of a grid that is wider than its
    cell, and not a good deal taller."""
    return "%dpx" % (header_size + min(rows, GRID_ROWS_SHOWN) * row_size + 36)


def _grid_of(ipydatagrid, frame, settings):
    """A DataGrid of the frame, with these (Python name, Lisp value) settings."""
    from traitlets import TraitError
    traits = {name: setting_for(check_trait_name(ipydatagrid.DataGrid, name, "table-grid"), value)
              for name, value in settings}
    try:
        return ipydatagrid.DataGrid(frame, **traits)
    except (TraitError, TypeError, ValueError) as e:
        raise LispError("table-grid: %s" % e)


def check_grid(grid, who):
    if not hasattr(grid, "_lisp_baseline"):
        raise LispError("%s: expected a grid made by table-grid, not %s" % (who, _brief(grid)))
    return grid


def grid_table(grid):
    """(grid-table grid) -- the table the grid shows now: the table it was made from, with the cells the user changed."""
    check_grid(grid, "grid-table")
    return table_from_frame(grid._lisp_table, grid._lisp_baseline, grid.data, grid._lisp_kinds, "grid-table")


def grid_set_table(grid, table):
    """(grid-set-table! grid table) -- shows another table in the grid (or the same one again, undoing the edits). A grid that
    is as tall as its rows becomes as tall as the rows of the new table, and one with the columns as wide as their text has them as wide
    as the text of the new table."""
    check_grid(grid, "grid-set-table!")
    frame, kinds = table_to_frame(table, "grid-set-table!")
    grid.data = frame
    grid._lisp_table, grid._lisp_baseline, grid._lisp_kinds = table, frame.copy(), kinds
    specs = getattr(grid, "_lisp_renderer_specs", [])
    renderer_widths = {}
    if specs:                                         # (a column of bars has the scale of the new numbers)
        ipydatagrid, _ = _datagrid("grid-set-table!")
        renderers, renderer_widths = build_renderers(ipydatagrid, renderer_columns(list_to_pairs([list_to_pairs([LispString(n), r]) for n, r in specs]), frame), frame)
        grid.renderers = renderers
    if grid._lisp_sizes is not None:                  # (a grid that is as tall as its rows is as tall as the new ones)
        grid.layout.height = height_for_rows(len(frame), *grid._lisp_sizes)
    if grid._lisp_fitted:                             # (and its columns are as wide as the text of the new ones)
        grid.column_widths = column_widths_for(frame, renderer_widths)
    return NIL


def grid_on_edit(grid, function, *options):
    """(grid-on-edit grid f [:output out] [:context x]) -- calls (f column row value) each time the user changes a cell: the
    column's name, the row's place in the table (from 0), and the new value. With :context x, x comes after them, as a fourth
    argument, which can say which grid it is."""
    check_grid(grid, "grid-on-edit")

    def convert(cell):
        column, row = str(cell["column"]), int(cell["row"])
        kind = grid._lisp_kinds.get(column, "text")
        return [LispString(column), row, read_cell(cell["value"], kind, column, row)]

    grid.on_cell_change(callback(function, callback_options(options, "grid-on-edit", ("output", "context")), convert))
    return NIL


def grid_on_click(grid, function, *options):
    """(grid-on-click grid f [:output out] [:context x]) -- calls (f column row value) each time the user clicks a cell of
    the table (not a heading): the column's name, the row's place in the table (from 0, whatever order the grid is sorted
    in), and the value in the cell. With :context x, x comes after them."""
    check_grid(grid, "grid-on-click")

    def convert(cell):
        if cell["region"] != "body":
            return None
        column = str(cell["column"])
        row = cell["primary_key_row"]
        row = int(row) if isinstance(row, (int, float, np.integer)) else int(cell["row"])
        kind = grid._lisp_kinds.get(column, "text")
        return [LispString(column), row, read_cell(cell["cell_value"], kind, column, row)]

    grid.on_cell_click(callback(function, callback_options(options, "grid-on-click", ("output", "context")), convert))
    return NIL


SPARKLINE_COLOR = "#4682b4"


def sparklines(series, *arguments):
    """(sparklines series [:width 100] [:height 18] [:color c] [:max m] [:fill #f]) -- a little chart of each of the vectors of numbers in `series`, a list
    of them, as the HTML text of an <svg> that fills a cell of a grid drawn by (html-renderer): a line (and the area under it, in a lighter color, unless
    :fill is #f), the numbers from 0 up to the biggest of them all (or :max), and the months from the first to the last of the longest, so that every chart
    has the same scale, and a vector that is shorter ends sooner. Returns a vector of the text, one for each. A vector with no numbers has none."""
    options = renderer_options(arguments, "sparklines", ("width", "height", "color", "max", "fill"))
    width, height = int(options.get("width") or 100), int(options.get("height") or 18)
    if width < 4 or height < 4:
        raise LispError("sparklines: :width and :height are in pixels, at least 4")
    color, fill = str(options.get("color") or SPARKLINE_COLOR), is_true(options.get("fill", True))
    arrays = []
    for one in pairs_to_list(series) if isinstance(series, Pair) or series is NIL else [series]:
        if not isinstance(one, LispVector):
            raise LispError("sparklines: expected a list of vectors of numbers, not %s in it" % _brief(one))
        arrays.append(np.asarray(one.items, dtype=np.float64))
    longest = max((len(a) for a in arrays), default=0)
    biggest = options.get("max")
    if biggest is None:
        biggest = max((float(np.nanmax(a)) for a in arrays if len(a) and not np.all(np.isnan(a))), default=0.0)
    if not (isinstance(biggest, (int, float)) and biggest > 0):
        biggest = 1.0
    texts = []
    for values in arrays:
        values = values[:longest]
        if not len(values):
            texts.append(LispString(""))
            continue
        places = np.unique(np.round(np.linspace(0, len(values) - 1, min(len(values), width))).astype(int))
        xs = 1 + places * (width - 2) / max(longest - 1, 1)
        ys = (height - 1) - np.clip(np.nan_to_num(values[places]), 0, biggest) / biggest * (height - 2)
        line = " ".join("%.1f,%.1f" % point for point in zip(xs, ys))
        area = ("<polygon points='%.1f,%d %s %.1f,%d' fill='%s' fill-opacity='0.25' stroke='none'/>" % (xs[0], height - 1, line, xs[-1], height - 1, color)
                if fill else "")
        texts.append(LispString("<svg xmlns='http://www.w3.org/2000/svg' width='%d' height='%d' viewBox='0 0 %d %d'>%s"
                                "<polyline points='%s' fill='none' stroke='%s' stroke-width='1.3'/></svg>" % (width, height, width, height, area, line, color)))
    return LispVector(texts)


def make_widget_builtins(show):
    """display-widget, which hands the widget to show, the environment's way of showing one (a notebook draws it)."""

    def display_widget(widget):
        """(display-widget w) -- shows a widget in the notebook, below the cell, where its output would go."""
        check_widget(widget, "display-widget")
        show(widget)
        return NIL

    return {"display-widget": display_widget}


BUILTINS = {
    "make-widget": make_widget,
    "widget?": is_widget,
    "widget-get": widget_get,
    "widget-set!": widget_set,
    "widget-tag": widget_tag,
    "widget-set-tag!": widget_set_tag,
    "widget-close": widget_close,
    "widget-link": widget_link,
    "widget-on-change": widget_on_change,
    "widget-on-click": widget_on_click,
    "widget-capture": widget_capture,
    "widget-clear": widget_clear,
    "column-slider": column_slider,
    "table-grid": table_grid,
    "grid-table": grid_table,
    "grid-set-table!": grid_set_table,
    "grid-on-edit": grid_on_edit,
    "grid-on-click": grid_on_click,
    "bar-renderer": bar_renderer,
    "html-renderer": html_renderer,
    "sparklines": sparklines,
}
