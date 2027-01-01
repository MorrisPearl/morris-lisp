; chess_board.lsp
;
; The chess program of chess.lsp, on a board you click, in a Jupyter notebook:
;
;   (load "chess_board.lsp")
;   (chess-board)                       ; the value of a cell shows it
;   (chess-board :human black)          ; the computer begins
;
; Click one of your pieces, and the squares it can go to are marked; click one of those, and it moves there, and the computer
; answers. To castle, click the king and then the square it goes to. A pawn that reaches the far rank becomes the piece that the
; menu says. It is also an example of an application with a form of its own (lib/application.lsp), and of a picture whose parts
; are clicked (lib/svg.lsp).

(load "chess.lsp")

(define chess-board--square-size 48)
(define chess-board--margin 24)                 ; the room at the left and below, for the ranks' numbers and the files' letters
(define chess-board--piece-size 38)
(define chess-board--label-size 14)
(define chess-board--mark-radius 7)             ; of the dot on a square that the chosen piece can go to
(define chess-board--mark-color "#3a7d44")
(define chess-board--chosen-color "#f6f669")    ; the square of the chosen piece
(define chess-board--last-move-color "#cdd26a") ; the two squares of the move before
(define chess-board--promotions '(("queen" . 5) ("rook" . 4) ("bishop" . 3) ("knight" . 2)))

; The application's values are
;   history   a list of chess-board--moment, the newest first: the game so far, whose last one is the position it began from
;   chosen    the square of the piece that was clicked, or '()
; and its field is promotion, a name in chess-board--promotions.
(defstruct chess-board--moment
  position
  (move '())        ; the move that led to it, and that move in notation; '() for the first
  (notation '()))

; ---------------------------------------------------------------------------
; The game
; ---------------------------------------------------------------------------

(define (chess-board--position app)
  (chess-board--moment-position (first (app-ref app 'history))))

(define (chess-board--start! app position)
  (app-set! app 'chosen '())
  (app-set! app 'history (list (make-chess-board--moment :position position))))

(define (chess-board--move! app move)
  "Makes the move, for the side whose turn it is."
  (let ((position (chess-board--position app)))
    (app-set! app 'chosen '())
    (app-set! app 'history (cons (make-chess-board--moment :position (make-move position move) :move move
                                                           :notation (move->text position move))
                                 (app-ref app 'history)))))

(define (chess-board--computer-moves! app human depth book)
  "The computer's move, if it is the computer's turn and the game is not over."
  (let ((position (chess-board--position app)))
    (unless (or (= (position-side position) human) (game-over-message position))
      (chess-board--move! app (computer-move position depth :book book)))))

(define (chess-board--moves-of-chosen app)
  "The legal moves of the piece that was chosen."
  (let ((chosen (app-ref app 'chosen)))
    (if (null? chosen)
        '()
        (filter (lambda (move) (= (move-from move) chosen)) (legal-moves (chess-board--position app))))))

(define (chess-board--move-to app square)
  "The chosen piece's move to the square, or #f if it has none. Of the four moves of a pawn that reaches the far rank, it is the one
that makes the piece the menu says."
  (let ((moves (filter (lambda (move) (= (move-to move) square)) (chess-board--moves-of-chosen app)))
        (promotion (cdr (assoc (app-ref app 'promotion) chess-board--promotions))))
    (find-if (lambda (move) (or (not (move-promotion move)) (= (move-promotion move) promotion))) moves)))

(define (chess-board--click! app human depth book square)
  "The user clicked the square: to move the chosen piece there, or to choose the piece on it."
  (let* ((position (chess-board--position app))
         (move (chess-board--move-to app square))
         (own-piece (> (* human (vector-ref (position-board position) square)) 0)))
    (cond (move
           (chess-board--move! app move)
           (widget-clear (application-messages app))
           (chess-board--computer-moves! app human depth book))
          ((and own-piece (= (position-side position) human)) (app-set! app 'chosen square))
          (else (app-set! app 'chosen '())))))

(define (chess-board--back-to-turn-of side history)
  "The history from the newest position where it was this side's turn, or '() if there is none."
  (cond ((null? history) '())
        ((= (position-side (chess-board--moment-position (first history))) side) history)
        (else (chess-board--back-to-turn-of side (rest history)))))

(define (chess-board--take-back! app human)
  "Takes back the human's last move, and the computer's answer to it."
  (let ((earlier (chess-board--back-to-turn-of human (rest (app-ref app 'history)))))
    (when (null? earlier)
      (error "There is no move of yours to take back."))
    (app-set! app 'chosen '())
    (app-set! app 'history earlier)))

; ---------------------------------------------------------------------------
; What the form shows
; ---------------------------------------------------------------------------

(define (chess-board--square-color app square)
  (cond ((equal? square (app-ref app 'chosen)) chess-board--chosen-color)
        ((member square (chess-board--moment-move (first (app-ref app 'history)))) chess-board--last-move-color)
        ((even? (+ (file-of square) (rank-of square))) dark-square)     ; a1 is dark
        (else light-square)))

(define (chess-board--draw app human)
  "The board, as human sees it. Each square's name, when it is clicked, is its number."
  (let* ((board (position-board (chess-board--position app)))
         (marked (map move-to (chess-board--moves-of-chosen app)))
         (size chess-board--square-size)
         (half (/ size 2))
         (board-size (* 8 size))                                        ; 8 squares on a side
         (ranks (ranks-seen-from human))
         (files (files-seen-from human)))
    (svg-picture (+ chess-board--margin board-size) (+ board-size chess-board--margin)
      (loop for rank in ranks for row from 0
            collect (svg-text (/ chess-board--margin 2) (+ (* row size) half) (+ rank 1) :align "middle" :size chess-board--label-size))
      (loop for file in files for column from 0
            collect (svg-text (+ chess-board--margin (* column size) half) (+ board-size (/ chess-board--margin 2)) (file-letter file)
                              :align "middle" :size chess-board--label-size))
      (loop for rank in ranks for row from 0
            collect (loop for file in files for column from 0
                          collect (let* ((here (square file rank))
                                         (piece (vector-ref board here))
                                         (name (number->string here))
                                         (x (+ chess-board--margin (* column size)))
                                         (y (* row size)))
                                    (list (svg-box x y size size :fill (chess-board--square-color app here) :border-width 0 :click name
                                                   :text (if (= piece empty) "" (piece-symbol piece)) :text-size chess-board--piece-size)
                                          (if (member here marked)
                                              (svg-circle (+ x half) (+ y half) chess-board--mark-radius :fill chess-board--mark-color
                                                          :border "white" :click name)
                                              '()))))))))

(define (chess-board--status app human)
  "Whose move it is, or how the game ended."
  (let* ((position (chess-board--position app))
         (side (side-name (position-side position))))
    (or (game-over-message position)
        (format "{} to move{}{}" side
                (if (= (position-side position) human) " (you)" " (the computer is thinking)")
                (if (in-check? position (position-side position)) ": check" "")))))

(define (chess-board--game app)
  "The moves of the game, in notation."
  (let ((history (reverse (app-ref app 'history))))
    (game-text (map chess-board--moment-notation (rest history))
               (position-side (chess-board--moment-position (first history))))))

; ---------------------------------------------------------------------------
; The form
; ---------------------------------------------------------------------------

(define (chess-board &key (human white) (depth 2) (position (initial-position)) (book #t) (variety 3))
  "A game against the computer, on a board you click: see the top of the file. The options are those of play-chess."
  (let* ((app (make-application))
         (new-game! (lambda ()
                      (chess-board--start! app position)
                      (chess-board--computer-moves! app human depth book))))
    (set-variety! variety)
    (chess-board--start! app position)
    (let ((page (app-page app
                  (app-text app '(history) (lambda () (chess-board--status app human)))
                  (app-picture app '(history chosen)
                               (lambda () (chess-board--draw app human))
                               (lambda (name) (chess-board--click! app human depth book (string->number name))))
                  (widget-row (app-button app "New game" new-game!)
                              (app-button app "Take back" (lambda () (chess-board--take-back! app human)))
                              (app-field app 'promotion (widget-dropdown (map car chess-board--promotions)
                                                                         :description "promote to" :width "200px")))
                  (app-text app '(history) (lambda () (chess-board--game app)) :html #t))))
      (chess-board--computer-moves! app human depth book)
      page)))
