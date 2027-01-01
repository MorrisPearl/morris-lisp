; svg.lsp
; =======
; Pictures made of boxes, lines, circles and text. Each part is a function call, and svg-picture puts them together:
;
;   (define two-steps
;     (svg-picture 260 60
;       (svg-line 100 30 160 30)
;       (svg-box 0 10 100 40 :text "Collateral" :click "collateral")
;       (svg-box 160 10 100 40 :text "Bonds" :fill "lightyellow" :click "bonds")))
;
;   (display-svg two-steps)                                                   ; the picture
;   (clickable-picture two-steps (lambda (name) (display name)))              ; the picture, whose boxes can be clicked
;
; Places and sizes are in pixels, from the top left corner: x goes to the right, and y goes down. A part is drawn over those
; before it. A color is a name ("steelblue") or a code ("#b58863"); "currentColor", which lines and text have unless you say
; otherwise, is the color of the text around the picture, so they can be seen in a dark notebook too.
;
; svg-group makes one part of several, so that a click anywhere on it is a click on it.
;
; :click gives a part a name, and clicking it then calls the function that clickable-picture was given, with that name. :tooltip
; is shown when the mouse rests on the part.
;
; The picture is SVG, a string, so what these functions don't draw can be written in SVG and put among the parts.

(define svg--font "font-family=\"sans-serif\"")

(define (svg--escape text)
  "The text with the characters that mean something in SVG written so that they don't."
  (let* ((text (string-replace (format "{}" text) "&" "&amp;"))     ; (first, since the others put in an &)
         (text (string-replace text "<" "&lt;"))
         (text (string-replace text ">" "&gt;")))
    (string-replace text "\"" "&quot;")))

(define (svg--part shape click tooltip)
  "The shape, SVG text, as a part that can be clicked (if click isn't the empty list) and that has a tooltip (if that isn't)."
  (if (and (null? click) (null? tooltip))
      shape
      (format "<g{}>{}{}</g>"
              (if (null? click) "" (format " data-click=\"{}\" style=\"cursor:pointer\"" (svg--escape click)))
              (if (null? tooltip) "" (format "<title>{}</title>" (svg--escape tooltip)))
              shape)))

(define (svg-picture width height &rest parts)
  "A picture, this wide and this high, with the parts drawn in order. A part is what svg-box, svg-line, svg-circle or svg-text
returns, or a list of parts."
  (format "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"{}\" height=\"{}\" viewBox=\"0 0 {} {}\">{}</svg>"
          width height width height (svg--together parts)))

(define (svg--together parts)
  "The text of the parts, a list whose items are parts or lists of them."
  (string-join (map (lambda (part) (if (string? part) part (svg--together part))) parts) ""))

(define (svg-group parts &key click tooltip)
  "One part made of several, a list of them."
  (svg--part (svg--together parts) click tooltip))

(define (svg-box x y width height &key (fill "white") (border "black") (border-width 1) (corner 0) (text "") (text-size 14)
                 (text-color "black") click tooltip)
  "A box, whose top left corner is at x, y, with the text, if there is one, in the middle. :corner rounds its corners: it is their
radius."
  (svg--part (string-append
               (format "<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" rx=\"{}\" fill=\"{}\" stroke=\"{}\" stroke-width=\"{}\"/>"
                       x y width height corner fill border border-width)
               (svg--text (+ x (/ width 2)) (+ y (/ height 2)) text text-size text-color "middle"))
             click tooltip))

(define (svg-circle x y radius &key (fill "white") (border "black") (border-width 1) (text "") (text-size 14) (text-color "black")
                    click tooltip)
  "A circle, whose middle is at x, y, with the text, if there is one, in the middle."
  (svg--part (string-append
               (format "<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{}\" stroke=\"{}\" stroke-width=\"{}\"/>"
                       x y radius fill border border-width)
               (svg--text x y text text-size text-color "middle"))
             click tooltip))

(define (svg-line x1 y1 x2 y2 &key (color "currentColor") (width 1) click tooltip)
  "A line from x1, y1 to x2, y2."
  (svg--part (format "<line x1=\"{}\" y1=\"{}\" x2=\"{}\" y2=\"{}\" stroke=\"{}\" stroke-width=\"{}\"/>" x1 y1 x2 y2 color width)
             click tooltip))

(define (svg-text x y text &key (size 14) (color "currentColor") (align "left") (bold #f) (italic #f) click tooltip)
  "A line of text. y is its middle, and x its left end, its middle or its right end, as :align says: \"left\", \"middle\" or \"right\"."
  (let ((anchor (assoc align '(("left" . "start") ("middle" . "middle") ("right" . "end")))))
    (unless anchor
      (error (format "svg-text: :align is \"left\", \"middle\" or \"right\", not {}" align)))
    (svg--part (svg--text x y text size color (cdr anchor) (string-append (if bold "font-weight=\"bold\" " "")
                                                                          (if italic "font-style=\"italic\" " "")))
               click tooltip)))

(define (svg--text x y text size color anchor &optional (style ""))
  "A line of text whose middle is at the height y, as SVG; anchor is what of it is at x, as SVG says it, and style is attributes that
make it bold or italic."
  (if (equal? text "")
      ""
      (format "<text x=\"{}\" y=\"{}\" font-size=\"{}\" fill=\"{}\" text-anchor=\"{}\" dominant-baseline=\"central\" {}{}>{}</text>"
              x y size color anchor style svg--font (svg--escape text))))
