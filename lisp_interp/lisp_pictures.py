"""Pictures in SVG, the language of drawings that browsers know: svg_picture, which checks one, and clickable-picture, a widget that
shows one in a notebook and calls a Lisp function when the user clicks a part of it. lib/svg.lsp makes the SVG.

How a click gets to Lisp. A part of the picture that can be clicked has an attribute data-click, whose value is its name. The widget
is a box of two: the picture (an HTML widget), and a text box that is never shown. A script in the page (CLICK_SCRIPT, which
lisp_jupyter.py sends with the widget) waits for a click on such a part, and types its name in the text box, as a user would; and
ipywidgets tells the kernel what is typed in a text box. So nothing needs to be installed but ipywidgets."""

import xml.dom.minidom
import xml.parsers.expat

from lisp_core import LispError, LispString, NIL
from lisp_widgets import _brief, _ipywidgets, callback, callback_options, check_widget

SVG_NAMESPACE = "http://www.w3.org/2000/svg"

# The names, in the page, of the widget and of its text box: the script finds them by these.
PICTURE_CLASS = "morris-lisp-picture"
CLICKED_CLASS = "morris-lisp-clicked"

# What the script types is the name and, after a space, the time: a second click on the same part would otherwise type what is
# there already, which is no change, and the kernel would not hear of it.
CLICK_SCRIPT = """
(function () {
  if (window.morrisLispPictures) { return; }
  window.morrisLispPictures = true;
  document.addEventListener('click', function (event) {
    var part = event.target.closest && event.target.closest('[data-click]');
    var picture = part && part.closest('.PICTURE_CLASS');
    if (!picture) { return; }
    var box = picture.querySelector('.CLICKED_CLASS input');
    box.value = part.getAttribute('data-click') + ' ' + Date.now();
    box.dispatchEvent(new Event('input', {bubbles: true}));
    box.dispatchEvent(new Event('change', {bubbles: true}));
  });
})();
""".replace("PICTURE_CLASS", PICTURE_CLASS).replace("CLICKED_CLASS", CLICKED_CLASS)


def svg_picture(text, who):
    """The <svg> element of the text, as text: an error, from the function called who, if the text is not a string of
    well-formed XML or its outermost element is not <svg>. A declaration (<?xml ...?>) or a comment before it is left out, and
    the SVG namespace is added if it has none, which a browser needs to draw it as a picture."""
    if not isinstance(text, LispString):
        raise LispError("%s: expected a string for svg, got %s" % (who, _brief(text)))
    try:
        document = xml.dom.minidom.parseString(str(text))
    except xml.parsers.expat.ExpatError as e:
        raise LispError("%s: the SVG is not well-formed XML: %s" % (who, e))
    svg = document.documentElement
    if svg.tagName != "svg":
        raise LispError("%s: expected an <svg> element, and the text is a <%s>" % (who, svg.tagName))
    if not svg.hasAttribute("xmlns"):
        svg.setAttribute("xmlns", SVG_NAMESPACE)
    return svg.toxml()


def clickable_picture(svg, function, *options):
    """(clickable-picture svg f [:output out] [:context x]) -- a widget that shows the picture that svg, a string
    "<svg ...>...</svg>", draws, and calls (f name) each time the user clicks a part that has a name: an element with the
    attribute data-click="name", which lib/svg.lsp gives a part that has :click. With :context x, calls (f name x)."""
    widgets = _ipywidgets("clickable-picture")
    picture = widgets.HTML(value=svg_picture(svg, "clickable-picture"))
    clicked = widgets.Text(layout=widgets.Layout(display="none"))
    clicked.add_class(CLICKED_CLASS)
    run = callback(function, callback_options(options, "clickable-picture", ("output", "context")),
                   lambda change: [LispString(change["new"].rpartition(" ")[0])])          # (without the time)
    clicked.observe(run, names="value")
    box = widgets.VBox(children=[picture, clicked])
    box.add_class(PICTURE_CLASS)
    return box


def is_clickable_picture(widget):
    return PICTURE_CLASS in getattr(widget, "_dom_classes", ())


def clickable_picture_set(widget, svg):
    """(clickable-picture-set! picture svg) -- shows another picture in a widget that clickable-picture made; a click on it calls
    the same function."""
    check_widget(widget, "clickable-picture-set!")
    if not is_clickable_picture(widget):
        raise LispError("clickable-picture-set!: expected a widget made by clickable-picture, not a %s" % type(widget).__name__)
    widget.children[0].value = svg_picture(svg, "clickable-picture-set!")
    return NIL


BUILTINS = {
    "clickable-picture": clickable_picture,
    "clickable-picture-set!": clickable_picture_set,
}
