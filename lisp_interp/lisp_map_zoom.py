"""Zooming and panning a clickable-map (lisp_map_layers.py makes the map; this has the script in the page, and the buttons).

What the user does: the buttons beside the map, a pinch on a trackpad, or the mouse's wheel with Ctrl or Cmd held down (without it,
the wheel scrolls the notebook, as it does everywhere else) make it larger or smaller; and dragging moves it.

How it works. A view is the part of the map that is shown: three numbers, x and y, where its upper left corner is, and its size, each
a share of the whole map's width or height. So "0 0 1" is the whole map, and "0.5 0 0.25" is a sixteenth of it, to the right of the
middle of the top.

  1. At once, the page shows the new view by stretching the picture that it has (by changing an SVG viewBox). That is quick, and
     works even while a cell is running, but what is stretched is blurred, and its lines are thick.
  2. When the view has stayed the same for a moment, the script types it in a hidden text box, as lisp_pictures.py's script does
     with a click, and the kernel draws that part of the map over again, sharp, and with names that there was no room for before.

If the user has moved on while the kernel was drawing, the new picture is stretched to the view that the user has come to, and the
kernel is asked again."""

from lisp_pictures import CHOSEN_CLASS, PICTURE_CLASS, TELL_FUNCTION

WHOLE_MAP = (0.0, 0.0, 1.0)     # the view of all of it
MOST_ZOOM = 1000                # the smallest view is the whole map's width divided by this
VIEW_DECIMALS = 8               # of a view's numbers as text: far less than a pixel, at the most zoom
REDRAW_MILLISECONDS = 250       # how long a view stays the same before the kernel draws it

# The names, in the page, of the parts of the map that the script uses
MAP_CLASS = "morris-lisp-map"               # the whole picture, with its title and color bar
FRAME_CLASS = "morris-lisp-map-frame"       # a rectangle just where the map is
WINDOW_CLASS = "morris-lisp-map-window"     # the <svg> in that place, whose viewBox is the view
VIEW_CLASS = "morris-lisp-view"             # the text box for the view
ZOOMED_CLASS = "morris-lisp-zoomed"         # the picture has this while less than the whole map is shown
DRAGGING_CLASS = "morris-lisp-dragging"     # and this while it is being dragged

# The map's <svg> tells the script three things: data-view, the view that it was drawn for; data-fit, a number that changes when the
# map is fitted to other places, so that a view of the old one means nothing; and data-layers, one that changes when it is given
# other layers, so that the place that was clicked last may not be there.
ZOOM_SCRIPT = """
(function () {
  if (window.morrisLispMaps) { return; }
  window.morrisLispMaps = true;
TELL_FUNCTION
  function mapOf(picture) { return picture.querySelector('.MAP_CLASS'); }
  function pictureAt(event) {                       // the picture of the map that the mouse is on, or null
    var map = event.target.closest && event.target.closest('.MAP_CLASS');
    return map && map.closest('.PICTURE_CLASS');
  }
  function drawnView(map) {
    var numbers = map.getAttribute('data-view').split(' ').map(Number);
    return {x: numbers[0], y: numbers[1], size: numbers[2]};
  }
  function viewText(view) {
    return [view.x, view.y, view.size].map(function (number) { return number.toFixed(VIEW_DECIMALS); }).join(' ');
  }

  // What the script remembers of a map: the view the user sees; the view the kernel was last asked for, until it comes; the
  // timer that will ask for one; and the name of the place that was clicked last.
  function stateOf(picture) {
    if (!picture.morrisLispMap) {
      var map = mapOf(picture);
      picture.morrisLispMap = {map: map, view: drawnView(map), asked: null, timer: null, chosen: null};
      new MutationObserver(function () { redrawn(picture); }).observe(picture, {childList: true, subtree: true});
    }
    return picture.morrisLispMap;
  }

  // Shows the view, by stretching the picture that there is.
  function show(picture) {
    var state = stateOf(picture), drawn = drawnView(state.map), frame = state.map.querySelector('.FRAME_CLASS');
    var left = Number(frame.getAttribute('x')), width = Number(frame.getAttribute('width'));
    var top = Number(frame.getAttribute('y')), height = Number(frame.getAttribute('height'));
    var share = state.view.size / drawn.size;
    state.map.querySelector('.WINDOW_CLASS').setAttribute('viewBox', [
      left + width * (state.view.x - drawn.x) / drawn.size, top + height * (state.view.y - drawn.y) / drawn.size,
      width * share, height * share].join(' '));
    state.map.classList.toggle('ZOOMED_CLASS', state.view.size < 1);
  }

  // The view to show now: kept inside the map, and drawn by the kernel if it stays.
  function moveTo(picture, x, y, size) {
    var state = stateOf(picture);
    size = Math.min(1, Math.max(1 / MOST_ZOOM, size));
    var view = {x: Math.min(1 - size, Math.max(0, x)), y: Math.min(1 - size, Math.max(0, y)), size: size};
    if (viewText(view) === viewText(state.view)) { return; }
    state.view = view;
    show(picture);
    clearTimeout(state.timer);
    state.timer = setTimeout(function () {
      state.timer = null;
      state.asked = viewText(state.view);
      tell(picture, 'VIEW_CLASS', state.asked + ' ' + state.map.getAttribute('data-fit'));
    }, REDRAW_MILLISECONDS);
  }
  // Makes the view times as large, keeping what is at a point of it (a share of its width and height) where it is.
  function zoom(picture, times, across, down) {
    var view = stateOf(picture).view;
    var size = Math.min(1, Math.max(1 / MOST_ZOOM, view.size * times));
    moveTo(picture, view.x + across * (view.size - size), view.y + down * (view.size - size), size);
  }

  // The kernel has put another picture in place of the old one.
  function redrawn(picture) {
    var state = stateOf(picture), old = state.map, map = mapOf(picture);
    if (!map || map === old) { return; }
    state.map = map;
    if (map.getAttribute('data-fit') !== old.getAttribute('data-fit')) {        // a map of somewhere else
      clearTimeout(state.timer);
      state.timer = state.asked = null;
    }
    // it is of the view that was asked for, or someone else changed it -- unless the user has moved on since
    if (state.timer === null && (state.asked === null || state.asked === map.getAttribute('data-view'))) {
      state.view = drawnView(map);
      state.asked = null;
    }
    show(picture);
    if (map.getAttribute('data-layers') !== old.getAttribute('data-layers')) { state.chosen = null; }
    var chosen = state.chosen && map.querySelector('[data-click="' + state.chosen + '"]');
    if (chosen) { chosen.classList.add('CHOSEN_CLASS'); }
  }

  function placeInFrame(picture, event) {           // where the mouse is, as a share of the map's width and height
    var box = mapOf(picture).querySelector('.FRAME_CLASS').getBoundingClientRect();
    return {across: (event.clientX - box.left) / box.width, down: (event.clientY - box.top) / box.height};
  }

  // (a browser reports a pinch on a trackpad as the wheel with Ctrl held down)
  document.addEventListener('wheel', function (event) {
    var picture = (event.ctrlKey || event.metaKey) && pictureAt(event);
    if (!picture) { return; }
    event.preventDefault();                         // (it would zoom the whole page)
    var mouse = placeInFrame(picture, event);
    var turned = Math.min(MOST_TURN, Math.max(-MOST_TURN, event.deltaY));
    zoom(picture, Math.exp(turned * ZOOM_PER_TURN), Math.min(1, Math.max(0, mouse.across)), Math.min(1, Math.max(0, mouse.down)));
  }, {passive: false});

  var drag = null;                                  // while the button is down on a map: where it went down, and the view then
  var dragged = false;                              // whether the mouse has moved since, so that it isn't a click
  document.addEventListener('mousedown', function (event) {
    dragged = false;
    var picture = event.button === 0 && !event.target.closest('[data-zoom]') && pictureAt(event);
    if (!picture) { return; }
    var mouse = placeInFrame(picture, event);
    if (mouse.across < 0 || mouse.across > 1 || mouse.down < 0 || mouse.down > 1) { return; }
    event.preventDefault();                         // (it would select text, or drag the picture as a file)
    drag = {picture: picture, mouse: mouse, x: event.clientX, y: event.clientY, view: stateOf(picture).view};
  });
  function endDrag() {
    if (drag) { drag.picture.classList.remove('DRAGGING_CLASS'); }
    drag = null;
  }
  document.addEventListener('mousemove', function (event) {
    if (!drag) { return; }
    if (!(event.buttons & 1)) { endDrag(); return; }            // (it was let go outside the window)
    if (!dragged && Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < DRAG_PIXELS) { return; }
    dragged = true;
    drag.picture.classList.add('DRAGGING_CLASS');
    var mouse = placeInFrame(drag.picture, event), view = drag.view;
    moveTo(drag.picture, view.x - (mouse.across - drag.mouse.across) * view.size,
           view.y - (mouse.down - drag.mouse.down) * view.size, view.size);
  });
  document.addEventListener('mouseup', endDrag);

  // Before anything else hears of a click: the one at the end of a drag isn't meant as one.
  window.addEventListener('click', function (event) {
    if (dragged) {
      dragged = false;
      event.stopPropagation();
      event.preventDefault();
      return;
    }
    var picture = pictureAt(event);
    if (!picture) { return; }
    var button = event.target.closest('[data-zoom]'), place = event.target.closest('[data-click]');
    if (button) {
      var times = Number(button.getAttribute('data-zoom'));
      if (times) { zoom(picture, times, 0.5, 0.5); } else { moveTo(picture, 0, 0, 1); }
    } else if (place) {
      stateOf(picture).chosen = place.getAttribute('data-click');
    }
  }, true);
})();
"""
DRAG_PIXELS = 4                 # the mouse moves at least this far in a drag: less is a click by an unsteady hand
MOST_TURN = 25                  # the most that one turn of a wheel counts for (a mouse's is 100 or so, a pinch's 1 to 10)
ZOOM_PER_TURN = 0.01            # so one notch of a mouse's wheel makes the map 1.28 times as large
for name, value in (("TELL_FUNCTION", TELL_FUNCTION), ("MAP_CLASS", MAP_CLASS), ("FRAME_CLASS", FRAME_CLASS),
                    ("WINDOW_CLASS", WINDOW_CLASS), ("PICTURE_CLASS", PICTURE_CLASS), ("VIEW_CLASS", VIEW_CLASS),
                    ("ZOOMED_CLASS", ZOOMED_CLASS), ("DRAGGING_CLASS", DRAGGING_CLASS), ("CHOSEN_CLASS", CHOSEN_CLASS),
                    ("VIEW_DECIMALS", VIEW_DECIMALS), ("MOST_ZOOM", MOST_ZOOM), ("REDRAW_MILLISECONDS", REDRAW_MILLISECONDS),
                    ("DRAG_PIXELS", DRAG_PIXELS), ("MOST_TURN", MOST_TURN), ("ZOOM_PER_TURN", ZOOM_PER_TURN)):
    ZOOM_SCRIPT = ZOOM_SCRIPT.replace(name, str(value))

ZOOM_STYLE = """
.BUTTON { cursor: pointer; }
.BUTTON rect { fill: white; stroke: #999999; }
.BUTTON path { fill: none; stroke: #333333; stroke-width: 2; }
.BUTTON:hover rect { fill: #e8e8e8; }
.ZOOMED .WINDOW { cursor: grab; }
.ZOOMED .FRAME { stroke: #bbbbbb; stroke-width: 2; }
.DRAGGING .MAP * { cursor: grabbing; }
""".replace("ZOOMED", ZOOMED_CLASS).replace("FRAME", FRAME_CLASS).replace("WINDOW", WINDOW_CLASS).replace("DRAGGING", DRAGGING_CLASS).replace(
    "MAP", MAP_CLASS).replace("BUTTON", "morris-lisp-zoom-button")

BUTTON_SIZE = 22                # pixels
BUTTON_GAP = 4                  # pixels: between two buttons, and between them and the map
BUTTONS_WIDTH = BUTTON_SIZE + BUTTON_GAP
# Each button: what it does, in words; how many times as large it makes the view (0 is the whole map); and its drawing, a path
BUTTONS = [("Zoom in (or pinch, or Ctrl or Cmd and the wheel)", 0.5, "M6,11H16M11,6V16"),
           ("Zoom out", 2, "M6,11H16"),
           ("The whole map", 0, "M5,11L11,5L17,11M7,10V17H15V10")]
BUTTONS_HEIGHT = len(BUTTONS) * (BUTTON_SIZE + BUTTON_GAP)


def zoom_buttons(left, top):
    """The SVG of the buttons, one under the other, from (left, top) down."""
    return "".join('<g class="morris-lisp-zoom-button" data-zoom="%g" transform="translate(%.1f,%.1f)"><title>%s</title>'
                   '<rect width="%d" height="%d" rx="4"/><path d="%s"/></g>'
                   % (times, left, top + number * (BUTTON_SIZE + BUTTON_GAP), words, BUTTON_SIZE, BUTTON_SIZE, drawing)
                   for number, (words, times, drawing) in enumerate(BUTTONS))


def view_text(view):
    """A view as the script writes it, so that the script can tell whether a picture is of the view that it asked for."""
    return " ".join("%.*f" % (VIEW_DECIMALS, number) for number in view)


def typed_view(text):
    """(view, fit): what the script typed, "x y size fit". The view is kept inside the map, and no smaller than it can be."""
    x, y, size, fit = text.split(" ")
    size = min(1.0, max(1.0 / MOST_ZOOM, float(size)))
    return (min(1 - size, max(0.0, float(x))), min(1 - size, max(0.0, float(y))), size), int(fit)
