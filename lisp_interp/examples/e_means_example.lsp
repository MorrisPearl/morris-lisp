; e_means_example.lsp
;
; e-means, the clustering algorithm that Meta's FAIR laboratory published in
; November 2026 (arXiv 2611.09501), next to the usual k-means, Lloyd's:
;
;   1. a picture: points in a plane, in 30 groups, and where each way puts
;      its 30 centers
;   2. a race: 20,000 points with 24 coordinates each, in 100 clusters. How
;      close are the points to their centers after 1, 2, and 3 looks at all
;      the data (epochs) by e-means, and after 25 by Lloyd's way
;      (or fewer, if it comes to a stop)?
;
; The work is done by lib/e_means.lsp, which explains the algorithm, step by
; step; this only makes up data and calls it. To cluster a table of your own:
;
;   (define found (e-means table '("column" "another") 10))
;   (clustering-centers found)                  ; a table: each cluster's size and center
;   (clustering-labels found)                   ; the number of each row's cluster
;
; It needs no network. Run it from the examples directory (it takes about
; half a minute):
;   python3 ../lisp_interpreter.py e_means_example.lsp
; It saves the picture in e_means.png; in a notebook, it's drawn too.

(load "e_means.lsp")

; --- Made-up data ---------------------------------------------------------------
(define (made-up-points count columns groups spread noise)
  "A table of count points. Each belongs to one of the groups, chosen at random, whose middle is at a random place, about
spread from 0 in each coordinate; the point is about noise from the middle in each coordinate."
  (let ((group-of-each (vector-map (lambda (i) (random-int 0 (- groups 1))) (vector-range count))))
    (apply make-table
           (append-map (lambda (column)
                         (let ((middles (random-normal-vector groups 0 spread)))
                           (list column (+ (vector-gather middles group-of-each) (random-normal-vector count 0 noise)))))
                       columns))))

; --- 1. A picture ----------------------------------------------------------------
; Both ways start from the same 30 points, chosen at random. Some groups get
; two or three of them, and some get none. Lloyd's centers can only creep
; toward the points nearest them, so some stay doubled up in one group, while
; another center has to serve two groups, from between them. e-means notices
; that one of a doubled-up pair is nearly useless, and moves it to divide the
; most spread-out cluster.
(define picture-groups 30)
(random-seed 4)
(define plane (made-up-points 5000 '("x" "y") picture-groups 10 0.5))

(define (picture name clustering)
  (let ((centers (clustering-centers clustering)))
    (list (list (list "points" (table-column plane "x") (table-column plane "y") :symbol "dot" :symbol-size 3 :color "silver")
                (list "centers" (table-column centers "x") (table-column centers "y") :symbol "plus" :symbol-size 14 :color "darkred"))
          :title (format "{}: {} epochs, average squared distance {:.2f}"
                         name (clustering-epochs clustering) (clustering-loss clustering plane)))))

(define by-lloyd (lloyd-k-means plane '("x" "y") picture-groups))
(define by-e-means (e-means plane '("x" "y") picture-groups))
(plot-panels (list (picture "Lloyd's k-means" by-lloyd) (picture "e-means" by-e-means))
             :title "The same points, and the same 30 starting centers" :height 12)
(save-chart "e_means.png")
(display (format "In the plane, e-means moved a center to a better place {} times.\n" (clustering-revivals by-e-means)))

; --- 2. A race --------------------------------------------------------------------
; The loss is the average squared distance from a point to its nearest
; center. It's measured on the points that were clustered, and on 5,000 more
; that neither way saw.
;
; How much e-means wins by depends on the data. With groups well apart, one
; epoch beats all of Lloyd's, because Lloyd's way gets stuck, as in the picture.
; With more groups than clusters, blurred together, nobody gets stuck, and
; e-means needs about 3 epochs to do as well as Lloyd's 25.
(define clusters 100)
(define columns (map (lambda (i) (format "x{}" i)) (iota 24 1)))
(define clustered-count 20000)
(define new-count 5000)

(define (race title groups noise)
  (random-seed 1)
  (let* ((points (made-up-points (+ clustered-count new-count) columns groups 1 noise))
         (clustered (table-head points clustered-count))
         (new (table-tail points new-count))
         (result (lambda (name clustering)
                   (list name (clustering-epochs clustering) (clustering-loss clustering clustered)
                         (clustering-loss clustering new)))))
    (display (format "\n{}:\n" title))
    (display-table
      (table-from-rows
        (cons (result "Lloyd's k-means" (lloyd-k-means clustered columns clusters))
              (map (lambda (epochs) (result "e-means" (e-means clustered columns clusters :epochs epochs))) '(1 2 3)))
        '("method" "epochs" "loss" "loss-on-new-points"))
      '(("loss" ".3f") ("loss-on-new-points" ".3f")))))

(race "100 groups, well apart" 100 0.7)
(race "400 groups, blurred together" 400 1.0)
