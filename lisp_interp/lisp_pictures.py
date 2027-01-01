"""Pictures in SVG, the language of drawings that browsers know: svg_picture, which checks one, and clickable-picture, a widget that
shows one in a notebook and calls a Lisp function when the user clicks a part of it, or rests the mouse on one. lib/svg.lsp makes
the SVG, and lisp_map_layers.py makes one of a map.

How a click gets to Lisp. A part of the picture that can be clicked has an attribute data-click, whose value is its name. The widget
is a box of two: the picture (an HTML widget), and a text box that is never shown. A script in the page (CLICK_SCRIPT, which
lisp_jupyter.py sends with the widget) waits for a click on such a part, and types its name in the text box, as a user would; and
ipywidgets tells the kernel what is typed in a text box. So nothing needs to be installed but ipywidgets.

How a tooltip gets to the page. There are two kinds, and the same script shows both in a small box beside the mouse. The text of one
is in the picture already, in the part's attribute data-tooltip. The other is made when it is wanted: when the mouse has rested on a
part for a moment, the script types the part's name (its data-hover, or else its data-click) in a second hidden text box; the kernel
calls the function that the picture was given with :tooltip, and puts the answer, marked with what was typed, in a hidden part of the
page; and the script, which watches that, shows it if the mouse is still on the same part. So a slow answer never shows up on the
wrong part."""

import html

import xml.dom.minidom
import xml.parsers.expat

from lisp_core import LispError, LispString, NIL, apply_proc, to_display_string
from lisp_widgets import _brief, _ipywidgets, callback, callback_options, check_function, check_widget

SVG_NAMESPACE = "http://www.w3.org/2000/svg"

# The names, in the page, of the widget and of its text box: the script finds them by these.
PICTURE_CLASS = "morris-lisp-picture"
CLICKED_CLASS = "morris-lisp-clicked"
HOVERED_CLASS = "morris-lisp-hovered"           # the text box for the part the mouse is on
ANSWER_CLASS = "morris-lisp-tooltip-answer"     # where the kernel puts the tooltip's text
CHOSEN_CLASS = "morris-lisp-chosen"             # the script gives this to the part that was clicked last

REST_MILLISECONDS = 120         # how long the mouse is on a part before its tooltip is wanted

# A function of the page's scripts, which types text and the time in one of a picture's hidden text boxes, and so tells the kernel. It
# returns what it typed, or null if the picture has no such box.
TELL_FUNCTION = """
  function tell(picture, boxClass, text) {
    var box = picture.querySelector('.' + boxClass + ' input');
    if (!box) { return null; }
    box.value = text + ' ' + Date.now();
    box.dispatchEvent(new Event('input', {bubbles: true}));
    box.dispatchEvent(new Event('change', {bubbles: true}));
    return box.value;
  }
"""

# What the script types is the name and, after a space, the time: a second click on the same part would otherwise type what is
# there already, which is no change, and the kernel would not hear of it.
CLICK_SCRIPT = """
(function () {
  if (window.morrisLispPictures) { return; }
  window.morrisLispPictures = true;
  function partAt(event, kinds) {
    var part = event.target.closest && event.target.closest(kinds);
    return part && part.closest('.PICTURE_CLASS') ? part : null;
  }
TELL_FUNCTION
  document.addEventListener('click', function (event) {
    var part = partAt(event, '[data-click]');
    if (!part) { return; }
    var picture = part.closest('.PICTURE_CLASS');
    picture.querySelectorAll('.CHOSEN_CLASS').forEach(function (old) { old.classList.remove('CHOSEN_CLASS'); });
    part.classList.add('CHOSEN_CLASS');
    tell(picture, 'CLICKED_CLASS', part.getAttribute('data-click'));
  });

  var tip = document.createElement('div');
  tip.className = 'morris-lisp-tip';
  tip.style.cssText = 'position:fixed;display:none;z-index:10000;pointer-events:none;max-width:320px;padding:4px 8px;' +
    'border-radius:4px;background:#222;color:white;font:12px/1.4 sans-serif;white-space:pre-line;box-shadow:0 1px 4px rgba(0,0,0,.4)';
  document.body.appendChild(tip);
  var hovered = null, asked = null, timer = null, mouseX = 0, mouseY = 0;

  function placeTip() {                 // below and to the right of the mouse, or on its other side at the edge of the window
    var gap = 14, width = tip.offsetWidth, height = tip.offsetHeight;
    tip.style.left = (mouseX + gap + width > window.innerWidth ? Math.max(0, mouseX - gap - width) : mouseX + gap) + 'px';
    tip.style.top = (mouseY + gap + height > window.innerHeight ? Math.max(0, mouseY - gap - height) : mouseY + gap) + 'px';
  }
  function showTip(text) {
    tip.textContent = text;
    tip.style.display = text ? 'block' : 'none';
    placeTip();
  }
  function forget() {
    clearTimeout(timer);
    hovered = asked = null;
    tip.style.display = 'none';
  }
  function watchAnswers(picture) {
    var answer = picture.querySelector('.ANSWER_CLASS');
    if (!answer || answer.morrisLispWatched) { return; }
    answer.morrisLispWatched = true;
    new MutationObserver(function () {
      var text = answer.querySelector('[data-for]');
      if (text && asked !== null && text.getAttribute('data-for') === asked) { showTip(text.textContent); }
    }).observe(answer, {childList: true, subtree: true, characterData: true, attributes: true});
  }
  function askForTip(part) {
    if (part.hasAttribute('data-tooltip')) { showTip(part.getAttribute('data-tooltip')); return; }
    var picture = part.closest('.PICTURE_CLASS');
    watchAnswers(picture);
    asked = tell(picture, 'HOVERED_CLASS', part.getAttribute('data-hover') || part.getAttribute('data-click'));
  }
  function noteMouse(event) {
    mouseX = event.clientX;
    mouseY = event.clientY;
  }
  document.addEventListener('mouseover', function (event) {
    noteMouse(event);
    var part = partAt(event, '[data-tooltip],[data-hover],[data-click]');
    if (part === hovered) { return; }
    forget();
    if (part) {
      hovered = part;
      timer = setTimeout(function () { askForTip(part); }, REST_MILLISECONDS);
    }
  });
  document.addEventListener('mousemove', function (event) {
    noteMouse(event);
    if (tip.style.display !== 'none') { placeTip(); }
  });
  document.addEventListener('scroll', forget, true);
  document.addEventListener('mouseleave', forget);
})();
"""
for name, value in (("TELL_FUNCTION", TELL_FUNCTION), ("PICTURE_CLASS", PICTURE_CLASS), ("CLICKED_CLASS", CLICKED_CLASS), ("HOVERED_CLASS", HOVERED_CLASS),
                    ("ANSWER_CLASS", ANSWER_CLASS), ("CHOSEN_CLASS", CHOSEN_CLASS), ("REST_MILLISECONDS", str(REST_MILLISECONDS))):
    CLICK_SCRIPT = CLICK_SCRIPT.replace(name, value)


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


def without_time(typed):
    """The part's name, from what the script typed: the name, a space, and the time."""
    return typed.rpartition(" ")[0]


def hidden_text_box(widgets, css_class, when_typed):
    """A text box that is never shown, for the script to type in: (when_typed change) is called each time it does."""
    box = widgets.Text(layout=widgets.Layout(display="none"))
    box.add_class(css_class)
    box.observe(when_typed, names="value")
    return box


def tooltip_widgets(widgets, text_for):
    """The two hidden widgets that answer the script when it asks for a part's tooltip: the text box it types the part's name in,
    and the place where the text that text_for(name) returns is put, marked with what was typed."""
    answer = widgets.HTML(layout=widgets.Layout(display="none"))
    answer.add_class(ANSWER_CLASS)

    def asked(change):
        text = text_for(without_time(change["new"]))
        answer.value = '<span data-for="%s">%s</span>' % (html.escape(change["new"]), html.escape(text))
    return [hidden_text_box(widgets, HOVERED_CLASS, asked), answer]


def tooltip_text(function, arguments):
    """The text a tooltip's function returns for these arguments: '() or #f for no tooltip. An error's message takes the text's
    place, since there is nowhere else beside the mouse to say what is wrong."""
    try:
        text = apply_proc(function, arguments)
    except Exception as e:
        return "Error: %s" % e
    return "" if text is NIL or text is False else to_display_string(text)


def picture_widget(svg, when_clicked, text_for=None):
    """The widget that shows a picture (an <svg> element, as text). when_clicked is called with the change of the hidden text box
    at each click, and text_for, if there is one, with a part's name when the mouse rests on it: it returns the tooltip."""
    import ipywidgets as widgets
    children = [widgets.HTML(value=svg), hidden_text_box(widgets, CLICKED_CLASS, when_clicked)]
    if text_for is not None:
        children += tooltip_widgets(widgets, text_for)
    box = widgets.VBox(children=children)
    box.add_class(PICTURE_CLASS)
    return box


def clickable_picture(svg, function, *options):
    """(clickable-picture svg f [:output out] [:context x] [:tooltip g]) -- a widget that shows the picture that svg, a string
    "<svg ...>...</svg>", draws, and calls (f name) each time the user clicks a part that has a name: an element with the
    attribute data-click="name", which lib/svg.lsp gives a part that has :click. With :context x, calls (f name x). With
    :tooltip g, calls (g name) when the mouse rests on such a part, and shows the text it returns beside the mouse."""
    who = "clickable-picture"
    _ipywidgets(who)
    found = callback_options(options, who, ("output", "context", "tooltip"))
    run = callback(function, found, lambda change: [LispString(without_time(change["new"]))])
    tooltip = found.get("tooltip", NIL)
    if tooltip is not NIL:
        check_function(tooltip, "%s: :tooltip" % who)
    return picture_widget(svg_picture(svg, who), run,
                          None if tooltip is NIL else lambda name: tooltip_text(tooltip, [LispString(name)]))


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
