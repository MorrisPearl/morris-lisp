; e_means.lsp
; ===========
; e-means: a faster way to do what k-means does, from Meta's FAIR laboratory: "e-means: outperforming k-means (in
; one-tenth the epochs)", by Bessa, Mazare, Szilvasy, Cabannes, Touvron, Picard, Douze and Jegou, arXiv 2611.09501,
; November 2026. This follows the paper's second version, and, where the paper leaves a detail open, Meta's own program
; (contrib/e_means in their Faiss library). The numbers of equations below are the paper's.
;
;   (e-means table columns k [:epochs 3] [:seed 0] [:batch-size b] [:peak-step a] [:revive #t])
;                                                 the rows of the table in k clusters: a clustering
;   (lloyd-k-means table columns k [:epochs 25] [:seed 0])
;                                                 the same by the usual way, Lloyd's, to compare with
;   (clustering-loss clustering table)            how far the table's rows are from their nearest centers: the average
;                                                 squared distance. The table may be rows the clustering never saw.
;
; THE PROBLEM. Each row is a point, whose coordinates are its values in the columns. Find k centers, so that the average
; squared distance from a point to its nearest center (the loss) is as small as it can be.
;
; LLOYD'S WAY, from 1957, is what "k-means" usually means: give every point to its nearest center; move each center to
; the average of its points; repeat. Every move needs a look at every point. A look at every point is called an epoch, and
; 25 epochs is usual.
;
; E-MEANS moves the centers many times in each epoch, after each small batch of points. Four ideas make that work:
;
;   1. Moving averages. A batch has only a few of a cluster's points, so a center can't just jump to their average. Each
;      cluster keeps a running count and a running sum of its points, in which older batches count for less and less;
;      the center is the sum divided by the count. (This is the "e": an exponential moving average.)
;   2. A step that shrinks. How much the newest batch counts for is the step. It starts at a peak, so the centers find
;      their places quickly, and falls along a cosine curve to a tenth of that, so they settle down.
;   3. Revival. Some centers start in a bad place, and are nearly useless: without them, their points would be almost as
;      close to another center. Every 5 batches, such a center is moved to where it helps the most: into the cluster that
;      is the most spread out, which the two of them then divide.
;   4. Formulas for the settings. The best batch size and peak step depend on the numbers of points, clusters, and
;      epochs. The authors ran many clusterings, and fitted a formula for each, so there is nothing to tune.
;
; At the end, each center is put at the plain average of the points it was given in the last epoch.
;
; The columns are compared as they are: put columns in different units (dollars and rates, say) on the same scale first.
; The formulas were fitted to large sets of points (100,000 and more) with 96 coordinates each. For a few thousand rows, use the
; builtin table-cluster, which is Lloyd's way from 10 different starts.
;
; The points are kept as a matrix: one flat vector of its rows, one after another, as matrix-vector-product takes it.

(define e-means-default-epochs 3)
(define lloyd-default-epochs 25)
(define e-means-final-step-share 0.1)           ; the last step, as a share of the peak step (epsilon, in equation 5)
(define e-means-starting-count 1e-10)           ; a cluster's running count before any batch: next to nothing
(define e-means-batches-between-revivals 5)
(define e-means-useless-share 0.3)              ; a center may be moved if losing it would cost less than this share of the median
(define e-means-largest-seed 1000000000)        ; the seeds of the shuffles are drawn from 0 to this

; The formulas for the settings (the paper's Table 2): each is a constant times powers of the problem's sizes.
(define e-means-batch-constant 0.035)
(define e-means-batch-clusters-power 0.13)
(define e-means-batch-points-power 0.88)
(define e-means-batch-epochs-power 0.81)
(define e-means-step-constant 0.824)
(define e-means-step-clusters-power -0.46)
(define e-means-step-batch-power 0.90)
(define e-means-step-points-power -0.45)
(define e-means-step-epochs-power -0.11)

; With few coordinates, Meta's program makes the batches smaller, which gives a lower loss there.
(define e-means-few-dimensions 16)
(define e-means-few-dimensions-divisor 8)

(defstruct clustering
  centers             ; a table with a row for each cluster: cluster (its number, from 1), size, and its center's coordinates
  labels              ; for each row of the table, the number of its cluster
  columns             ; the names of the columns that were compared
  epochs              ; how many times every point was looked at
  losses              ; the loss in each epoch, measured while the centers were moving
  batch-size          ; points looked at between moves of the centers
  peak-step           ; how much the first batch counted for, from 0 to 1 (1 for Lloyd's way)
  revivals)           ; how many times a center was moved to divide another cluster

; What e-means knows about a cluster while it runs. Each of count, cost and spread is a moving average over the batches.
(defstruct e-means--cluster
  center              ; its coordinates
  count               ; its number of points in a batch (N in the paper)
  cost                ; what losing it would add to the squared distances, its points going to their second-nearest centers (R)
  spread              ; a vector along its long axis, the direction its points vary the most in. Its length is their
                      ; variance in that direction, times count (U)
  axis                ; the same direction, as a vector of length 1 (u)
  moved-at)           ; the last batch of the last epoch after which it was revived, or -1

; A revival in the last epoch: after batch, the cluster numbered revived was moved to divide the one numbered donor.
(defstruct e-means--move batch revived donor)


; --- Points and distances ------------------------------------------------------------------------------------------

(define (e-means--points table columns)
  "The table's rows as a matrix of points."
  (let* ((dimensions (length columns))
         (count (table-row-count table))
         (end-to-end (apply vector-append (map (lambda (name) (table-column table name)) columns)))
         (places (vector-grid count dimensions)))                ; a row number and a column number for each coordinate
    (when (> (vector-sum (vector-nan? end-to-end)) 0)
      (error "clustering: a row is missing a value in one of these columns:" columns))
    (vector-gather end-to-end (+ (first places) (* count (second places))))))

(define (e-means--rows points dimensions row-numbers)
  "The matrix of just these rows of points, in this order."
  (let ((places (vector-grid (vector-length row-numbers) dimensions)))
    (vector-gather points (+ (* dimensions (vector-gather row-numbers (first places))) (second places)))))

(define (e-means--row points dimensions row-number)
  (vector-slice points (* row-number dimensions) (* (+ row-number 1) dimensions)))

(define (e-means--dot a b) (vector-sum (* a b)))

(define (e-means--squared-lengths points dimensions)
  "The sum of the squares of each point's coordinates."
  (matrix-vector-product (* points points) (make-vector dimensions 1)))

(define (e-means--squared-distances points squared-lengths center)
  "From each point x to the center c: |x - c|^2, worked out as |x|^2 - 2 x.c + |c|^2, which needs one matrix product."
  (+ (- squared-lengths (* 2 (matrix-vector-product points center)))
     (e-means--dot center center)))

; For each point: the numbers of its nearest and second-nearest centers (from 0), and its squared distances from them.
(defstruct e-means--nearest first second first-distance second-distance)

(define (e-means--find-nearest points centers)
  "Looks at every center, one at a time, keeping the best two so far for each point."
  (let* ((dimensions (vector-length (car centers)))
         (squared-lengths (e-means--squared-lengths points dimensions))
         (count (vector-length squared-lengths))
         (first (make-vector count 0))
         (second (make-vector count 0))
         (first-distance (make-vector count inf))
         (second-distance (make-vector count inf))
         (number 0))
    (dolist (center centers)
      (let* ((distance (e-means--squared-distances points squared-lengths center))
             (nearest? (< distance first-distance))
             (next-nearest? (< distance second-distance)))       ; (true of the nearest too, which is tested for first)
        (set! second (vector-where nearest? first (vector-where next-nearest? number second)))
        (set! second-distance (vector-where nearest? first-distance (vector-where next-nearest? distance second-distance)))
        (set! first (vector-where nearest? number first))
        (set! first-distance (vector-where nearest? distance first-distance))
        (incf number)))
    (make-e-means--nearest :first first :second second :first-distance first-distance :second-distance second-distance)))


; --- The settings --------------------------------------------------------------------------------------------------

(define (e-means--nearest-power-of-two x) (expt 2 (max 0 (round (/ (log x) (log 2))))))

(define (e-means--choose-batch-size points clusters epochs dimensions)
  "Equation 7: the largest batch that gives a loss within 0.2% of the best, by the authors' experiments."
  (let ((size (* e-means-batch-constant
                 (expt clusters e-means-batch-clusters-power)
                 (expt points e-means-batch-points-power)
                 (expt epochs e-means-batch-epochs-power))))
    (min points
         (e-means--nearest-power-of-two
           (if (<= dimensions e-means-few-dimensions) (/ size e-means-few-dimensions-divisor) size)))))

(define (e-means--choose-peak-step points clusters epochs batch-size)
  "Equation 6: the step to start with, for this batch size."
  (min 1 (* e-means-step-constant
            (expt clusters e-means-step-clusters-power)
            (expt batch-size e-means-step-batch-power)
            (expt points e-means-step-points-power)
            (expt epochs e-means-step-epochs-power))))

(define (e-means--step peak-step batch batches)
  "Equation 5: the step for this batch (from 0), which falls from the peak along half a wave of a cosine."
  (let ((height (/ (+ 1 (cos (/ (* pi batch) batches))) 2)))     ; from 1 at the first batch, to nearly 0 at the last
    (* peak-step (+ e-means-final-step-share (* (- 1 e-means-final-step-share) height)))))


; --- Moving the centers --------------------------------------------------------------------------------------------

(define (e-means--new-cluster center)
  (let* ((dimensions (vector-length center))
         (direction (random-normal-vector dimensions)))
    (make-e-means--cluster :center center :count e-means-starting-count :cost 0 :spread (make-vector dimensions 0.0)
                           :axis (/ direction (sqrt (e-means--dot direction direction))) :moved-at -1)))

(define (e-means--spread-length cluster)
  (let ((spread (e-means--cluster-spread cluster)))
    (sqrt (e-means--dot spread spread))))

(define (e-means--update-cluster! cluster number points nearest step)
  "Takes one batch of points into a cluster's moving averages, and moves its center. A moving average becomes
(1 - step) times what it was, plus step times the batch's value (equations 2, 17 and 18)."
  (let* ((keep (- 1 step))
         (members (= (e-means--nearest-first nearest) number))                       ; 1 for its points, 0 for the others
         (member-count (vector-sum members))
         (old-center (e-means--cluster-center cluster))
         (old-count (* keep (e-means--cluster-count cluster)))
         (old-spread (* keep (e-means--cluster-spread cluster)))
         (old-cost (* keep (e-means--cluster-cost cluster))))
    (if (= member-count 0)
        (begin                                   ; the sum shrinks as the count does, so the center stays where it is
          (e-means--cluster-count-set! cluster old-count)
          (e-means--cluster-spread-set! cluster old-spread)
          (e-means--cluster-cost-set! cluster old-cost))
        (let* ((axis (e-means--cluster-axis cluster))
               (member-sum (transpose-matrix-vector-product points members))
               (new-count (+ old-count (* step member-count)))
               (extra-distances (- (e-means--nearest-second-distance nearest) (e-means--nearest-first-distance nearest)))
               ; How far along the axis each of its points is from the center; then the sum of the points' positions (from
               ; the center), each times that. Repeated, this turns the axis toward the direction they vary most in.
               (along-axis (* members (- (matrix-vector-product points axis) (e-means--dot old-center axis))))
               (batch-spread (- (transpose-matrix-vector-product points along-axis) (* (vector-sum along-axis) old-center))))
          (e-means--cluster-center-set! cluster (/ (+ (* old-count old-center) (* step member-sum)) new-count))
          (e-means--cluster-count-set! cluster new-count)
          (e-means--cluster-cost-set! cluster (+ old-cost (* step (vector-sum (vector-select extra-distances members)))))
          (e-means--cluster-spread-set! cluster (+ old-spread (* step batch-spread)))
          (let ((spread-length (e-means--spread-length cluster)))
            (when (> spread-length 0)
              (e-means--cluster-axis-set! cluster (/ (e-means--cluster-spread cluster) spread-length))))))))


; --- Revival -------------------------------------------------------------------------------------------------------

(define (e-means--split-gain cluster)
  "About how much dividing this cluster in two would take off the squared distances: for points spread in a bell curve,
2/pi of their variance along the long axis."
  (* (/ 2 pi) (e-means--spread-length cluster)))

(define (e-means--divide! donor revived batch)
  "Moves revived into donor's cluster: the two go on either side of donor's center, along its long axis, each where the
average of its half of the points should be (equation 19), and share what donor had."
  (let* ((center (e-means--cluster-center donor))
         (axis (e-means--cluster-axis donor))
         (distance (sqrt (/ (* 2 (e-means--spread-length donor)) (* pi (e-means--cluster-count donor)))))
         (half-count (/ (e-means--cluster-count donor) 2))
         (half-cost (/ (e-means--cluster-cost donor) 2))
         (half-spread (/ (e-means--cluster-spread donor) 2)))
    (e-means--cluster-center-set! donor (- center (* distance axis)))
    (e-means--cluster-center-set! revived (+ center (* distance axis)))
    (dolist (cluster (list donor revived))
      (e-means--cluster-count-set! cluster half-count)
      (e-means--cluster-cost-set! cluster half-cost)
      (e-means--cluster-spread-set! cluster half-spread)
      (e-means--cluster-axis-set! cluster axis))
    (e-means--cluster-moved-at-set! revived batch)))

(define (e-means--revive! clusters batch)
  "Moves the centers that are nearly useless into the clusters that are the most spread out, the most useless to the most
spread out, as long as that is expected to lower the loss. The moves made, a list."
  (let* ((median-cost (vector-median (list->vector (map e-means--cluster-cost clusters))))
         (useless? (lambda (number)
                     (let ((cost (e-means--cluster-cost (list-ref clusters number))))
                       (or (= cost 0) (< cost (* e-means-useless-share median-cost))))))
         (numbers (iota (length clusters)))
         (candidates (sort (filter useless? numbers)
                           (lambda (number) (e-means--cluster-cost (list-ref clusters number)))))
         (donors (sort (filter (lambda (number) (not (useless? number))) numbers)
                       (lambda (number) (e-means--spread-length (list-ref clusters number))) :descending #t))
         (moves '()))
    ; The costs rise along the one list, and the gains fall along the other: after the first pair that isn't worth
    ; moving, none is.
    (while (and (pair? candidates) (pair? donors)
                (> (e-means--split-gain (list-ref clusters (car donors)))
                   (e-means--cluster-cost (list-ref clusters (car candidates)))))
      (e-means--divide! (list-ref clusters (car donors)) (list-ref clusters (car candidates)) batch)
      (push (make-e-means--move :batch batch :revived (car candidates) :donor (car donors)) moves)
      (set! candidates (cdr candidates))
      (set! donors (cdr donors)))
    (reverse moves)))


; --- The end -------------------------------------------------------------------------------------------------------

(define (e-means--relabel points dimensions clusters first second batches moves)
  "The cluster of each point of the last epoch. It is the one the point was given to (first), unless a revival changed
that cluster later in the epoch. If the cluster's center was taken away, the point goes to its second-nearest (second), or
if that one was taken away too, to the nearest of the centers where they are now. If the cluster was divided, the point
goes to the nearer of the two halves. batches has the batch each point was in; moves, the epoch's revivals in order."
  (let* ((moved-at (list->vector (map e-means--cluster-moved-at clusters)))
         (taken-away? (<= batches (vector-gather moved-at first)))
         (second-too? (vector-and taken-away? (<= batches (vector-gather moved-at second))))
         (labels (vector-where taken-away? second first))
         (settled? taken-away?)
         (row-numbers (vector-range (vector-length first)))
         (center-of (lambda (number) (e-means--cluster-center (list-ref clusters number))))
         (distances (lambda (rows number)
                      (e-means--squared-distances rows (e-means--squared-lengths rows dimensions) (center-of number))))
         (change-labels! (lambda (changed-rows new-labels)
                           (let ((places (vector-positions changed-rows row-numbers)))       ; -1 for a row not changed
                             (set! labels (vector-where (>= places 0)
                                                        (vector-gather new-labels (vector-clip places 0 inf))
                                                        labels))))))
    (when (> (vector-sum second-too?) 0)
      (let* ((rows (vector-select row-numbers second-too?))
             (centers (map e-means--cluster-center clusters)))
        (change-labels! rows (e-means--nearest-first
                               (e-means--find-nearest (e-means--rows points dimensions rows) centers)))))
    (dolist (move moves)
      (let* ((donor (e-means--move-donor move))
             (revived (e-means--move-revived move))
             (divided? (vector-and (= first donor) (<= batches (e-means--move-batch move)) (vector-not settled?)))
             (rows (vector-select row-numbers divided?)))
        (set! settled? (vector-or settled? divided?))             ; only the first division after the point's batch counts
        (when (and (> (vector-length rows) 0)
                   (= (vector-ref moved-at revived) (e-means--move-batch move)))             ; (not moved again since)
          (let ((members (e-means--rows points dimensions rows)))
            (change-labels! rows (vector-where (< (distances members revived) (distances members donor)) revived donor))))))
    labels))

(define (e-means--averages points labels centers)
  "The average of each cluster's points; a cluster with none keeps the center it has."
  (let ((number -1))
    (map (lambda (center)
           (incf number)
           (let* ((members (= labels number))
                  (count (vector-sum members)))
             (if (= count 0) center (/ (transpose-matrix-vector-product points members) count))))
         centers)))

(define (e-means--centers-table centers labels columns)
  (let* ((k (length centers))
         (sizes (list->vector (map (lambda (number) (vector-sum (= labels number))) (iota k))))
         (coordinate (lambda (place) (list->vector (map (lambda (center) (vector-ref center place)) centers)))))
    (table-add-columns (make-table "cluster" (vector-range 1 (+ k 1)) "size" sizes)
                       (map (lambda (name place) (cons name (coordinate place))) columns (iota (length columns))))))

(define (e-means--check-arguments table columns k epochs)
  (unless (and (integer? k) (>= k 1) (<= k (table-row-count table)))
    (error "clustering: k is a whole number from 1 to the number of rows," (table-row-count table) "-- not" k))
  (unless (and (integer? epochs) (>= epochs 1))
    (error "clustering: :epochs is a whole number of 1 or more, not" epochs)))

(define (e-means--shuffled-rows count)
  "The numbers from 0 to count - 1, in a random order."
  (car (vectors-shuffle (list (vector-range count)) (random-int 0 e-means-largest-seed))))

(define (e-means--random-centers points dimensions count k)
  "k different points, chosen at random."
  (map (lambda (row-number) (e-means--row points dimensions row-number))
       (vector->list (vector-take (e-means--shuffled-rows count) k))))


; --- The two ways --------------------------------------------------------------------------------------------------

(define (e-means table columns k &key (epochs e-means-default-epochs) (seed 0) (batch-size #f) (peak-step #f) (revive #t))
  "The rows of table in k clusters of nearby points, by e-means (see the top of e_means.lsp): a clustering, whose centers
are a table, and whose labels say which cluster each row is in. columns is a list of the names of the columns to compare
the rows by, as they are, so put them on the same scale first. :epochs is how many times to look at every row. :batch-size
and :peak-step are chosen by the paper's formulas unless given, and :revive #f leaves a useless center where it is. The
same :seed gives the same clusters again (it is given to random-seed)."
  (e-means--check-arguments table columns k epochs)
  (random-seed seed)
  (let* ((points (e-means--points table columns))
         (dimensions (length columns))
         (count (table-row-count table))
         (batch-size (if batch-size (min batch-size count) (e-means--choose-batch-size count k epochs dimensions)))
         (peak-step (if peak-step peak-step (e-means--choose-peak-step count k epochs batch-size)))
         (batches-per-epoch (ceiling (/ count batch-size)))      ; the last batch of an epoch may be a short one
         (batches (* epochs batches-per-epoch))
         (clusters (map e-means--new-cluster (e-means--random-centers points dimensions count k)))
         (losses '())
         (revivals 0)
         (batch 0)                                               ; counts the batches of all the epochs
         ; For the last epoch: its points, in the order they were looked at, and what became of them
         (order #f) (shuffled #f) (firsts '()) (seconds '()) (moves '()))
    (dotimes (epoch epochs)
      (set! order (e-means--shuffled-rows count))
      (set! shuffled (e-means--rows points dimensions order))
      (set! firsts '())
      (set! seconds '())
      (set! moves '())
      (dolist (cluster clusters) (e-means--cluster-moved-at-set! cluster -1))
      (let ((total-distance 0))
        (dotimes (batch-in-epoch batches-per-epoch)
          (let* ((start (* batch-in-epoch batch-size))
                 (end (min count (+ start batch-size)))
                 (batch-points (vector-slice shuffled (* start dimensions) (* end dimensions)))
                 (nearest (e-means--find-nearest batch-points (map e-means--cluster-center clusters)))
                 (step (e-means--step peak-step batch batches))
                 (number 0))
            (dolist (cluster clusters)
              (e-means--update-cluster! cluster number batch-points nearest step)
              (incf number))
            (incf total-distance (vector-sum (e-means--nearest-first-distance nearest)))
            (push (e-means--nearest-first nearest) firsts)
            (push (e-means--nearest-second nearest) seconds)
            (incf batch)
            (when (and revive (> k 1) (= (remainder batch e-means-batches-between-revivals) 0))
              (let ((new-moves (e-means--revive! clusters batch-in-epoch)))
                (incf revivals (length new-moves))
                (set! moves (append moves new-moves))))))
        (push (/ total-distance count) losses)))
    (let* ((batch-of-each (vector-map (lambda (place) (quotient place batch-size)) (vector-range count)))
           (labels (e-means--relabel shuffled dimensions clusters (apply vector-append (reverse firsts))
                                     (apply vector-append (reverse seconds)) batch-of-each moves))
           (centers (e-means--averages shuffled labels (map e-means--cluster-center clusters)))
           (place-in-epoch (vector-positions order (vector-range count))))       ; where each row of the table was looked at
      (make-clustering
        :centers (e-means--centers-table centers labels columns)
        :labels (+ 1 (vector-gather labels place-in-epoch))
        :columns columns :epochs epochs :losses (list->vector (reverse losses))
        :batch-size batch-size :peak-step peak-step :revivals revivals))))

(define (lloyd-k-means table columns k &key (epochs lloyd-default-epochs) (seed 0))
  "The rows of table in k clusters of nearby points, by Lloyd's way, the usual k-means: a clustering, as e-means gives,
to compare with it. It starts from the centers e-means starts from with the same :seed. It stops before :epochs if no row
changes cluster."
  (e-means--check-arguments table columns k epochs)
  (random-seed seed)
  (let* ((points (e-means--points table columns))
         (count (table-row-count table))
         (centers (e-means--random-centers points (length columns) count k))
         (labels (make-vector count -1))
         (changes count)
         (losses '()))
    (while (and (> changes 0) (< (length losses) epochs))
      (let* ((nearest (e-means--find-nearest points centers))
             (new-labels (e-means--nearest-first nearest)))
        (set! changes (vector-sum (vector/= new-labels labels)))
        (set! labels new-labels)
        (set! centers (e-means--averages points labels centers))
        (push (vector-mean (e-means--nearest-first-distance nearest)) losses)))
    (make-clustering
      :centers (e-means--centers-table centers labels columns)
      :labels (+ 1 labels)
      :columns columns :epochs (length losses) :losses (list->vector (reverse losses))
      :batch-size count :peak-step 1 :revivals 0)))

(define (clustering-loss clustering table)
  "The average squared distance from the rows of table to the nearest of the clustering's centers: the lower, the better.
The table needs the columns that were clustered; its rows may be ones that the clustering was not made from."
  (let* ((columns (clustering-columns clustering))
         (center-points (e-means--points (clustering-centers clustering) columns))
         (centers (map (lambda (number) (e-means--row center-points (length columns) number))
                       (iota (table-row-count (clustering-centers clustering))))))
    (vector-mean (e-means--nearest-first-distance (e-means--find-nearest (e-means--points table columns) centers)))))
