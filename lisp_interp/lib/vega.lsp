; vega.lsp
;
; Draws a Vega or Vega-Lite specification in a notebook, with its interactivity working: tooltips, selections, zooming
; and panning, and the signals and parameters (sliders, drop-down lists, mouse position, ...) that the specification
; defines. The specification is Lisp data, the same as its JSON: an object is a hash table, an array a list (see
; parse-json and json-text). A string of JSON works too, so a .vg or .json file can be drawn with
; (vega-plot (read-text-file "chart.vg")).
;
; The picture is drawn by the vega-embed JavaScript library in the notebook's browser, which needs a connection to the
; internet to load it the first time. It is drawn inside a frame of its own, so that the notebook's styles do not change
; it, and the specification's scripts cannot reach the notebook.
;
; Usage:
;   (vega-plot spec)
;   (vega-plot spec :signals '(("cutoff" 50) ("color" "red")))   ; start the signals (or Vega-Lite params) at these values
;   (vega-plot spec :frame-height 600)                           ; a taller frame, for a chart with a lot below it
;   (vega-html spec)                                             ; the HTML, a string, to save or to put on a page
;
; Keys:
;   :signals       a list of (name value): the signals of a Vega specification, or the params of a Vega-Lite one, that
;                  start at a value other than the one in the specification (none)
;   :frame-height  the frame's height in pixels until the chart is drawn; then the frame is made as tall as the chart,
;                  controls included (450)
;
; On the console, where nothing can be drawn, vega-plot writes the specification's JSON.

(define vega--library-versions
  '(("vega" "6.4.0") ("vega-lite" "6.5.0") ("vega-embed" "7.4.0")))

(define vega--frame-height-default 450)

; The script tag that loads a library from the jsdelivr network.
(define (vega--script-tag library-and-version)
  (string-append "<script src=\"https://cdn.jsdelivr.net/npm/" (first library-and-version) "@"
                 (second library-and-version) "\"></script>"))

; The specification as JSON text, safe to put in a <script> tag: "</" would end the tag, and "<\/" means the same in JSON.
(define (vega--spec-json spec)
  (let ((text (if (string? spec) spec (json-text spec))))
    (parse-json text)                    ; an error here, in Lisp, says the text is not JSON
    (string-replace text "</" "<\\/")))

; The page that draws the specification: vega-embed puts the chart in the page, the signals are set, and the frame is
; resized to the page whenever the page changes size (a chart with a slider has more below it than one without).
(define (vega--page spec signals)
  (string-append
   "<!doctype html><html><head><meta charset=\"utf-8\">"
   (apply string-append (map vega--script-tag vega--library-versions))
   "<style>body{margin:0;font-family:sans-serif}"
   " .vega-bindings{margin-top:8px} .vega-bind{display:block;margin:2px 0}</style></head><body>"
   "<div id=\"chart\"></div>"
   "<script type=\"application/json\" id=\"spec\">" (vega--spec-json spec) "</script>"
   "<script type=\"application/json\" id=\"signals\">" (json-text signals) "</script>"
   "<script>"
   "var spec = JSON.parse(document.getElementById('spec').textContent);"
   "var signals = JSON.parse(document.getElementById('signals').textContent);"
   "function fitFrame() {"
   "  try { window.frameElement.style.height = (document.body.scrollHeight + 16) + 'px'; } catch (e) {}"
   "}"
   "vegaEmbed('#chart', spec, {actions: true}).then(function (result) {"
   "  signals.forEach(function (pair) { result.view.signal(pair[0], pair[1]); });"
   "  return result.view.runAsync();"
   "}).then(fitFrame).catch(function (error) {"
   "  document.getElementById('chart').textContent = 'Vega error: ' + error;"
   "  fitFrame();"
   "});"
   "new ResizeObserver(fitFrame).observe(document.body);"
   "</script></body></html>"))

; The page as the value of an iframe's srcdoc attribute: & and \" must be escaped.
(define (vega--escape-attribute text)
  (string-replace (string-replace text "&" "&amp;") "\"" "&quot;"))

(define (vega-html spec &key (signals '()) (frame-height vega--frame-height-default))
  (string-append "<iframe style=\"width:100%;border:0\" height=\"" (number->string frame-height)
                 "\" srcdoc=\"" (vega--escape-attribute (vega--page spec signals)) "\"></iframe>"))

(define (vega-plot spec &key (signals '()) (frame-height vega--frame-height-default))
  (display-html (vega-html spec :signals signals :frame-height frame-height)
                (vega--spec-json spec)))
