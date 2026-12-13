"""lib/e_means.lsp: e-means, Lloyd's k-means, and the loss of a clustering.

The main test is against another program: reference_e_means, below, is the paper's algorithm (arXiv 2611.09501, version 2)
written one point and one cluster at a time, keeping the sums S and counts N as the paper writes them, with no thought
for speed. Given the same random draws, it must agree with the library about every center and every label.
"""

import collections

from support import *  # noqa: F401,F403 -- the interpreter's modules, numpy, and LispTestCase

STARTING_COUNT = 1e-10
FINAL_STEP_SHARE = 0.1
BATCHES_BETWEEN_REVIVALS = 5
USELESS_SHARE = 0.3


def squared_distance(a, b):
    return float(((a - b) ** 2).sum())


def two_nearest(point, centers):
    """The numbers of the nearest and second-nearest centers, and the squared distances from them."""
    distances = [squared_distance(point, c) for c in centers]
    order = sorted(range(len(centers)), key=lambda j: distances[j])
    return order[0], order[1], distances[order[0]], distances[order[1]]


def reference_e_means(points, starts, axes, orders, batch_size, peak_step):
    """starts: the starting centers. axes: each cluster's starting axis. orders: for each epoch, the order of the points.
    Returns the centers, the label of each point (from 0), the number of revivals, and how many points of the last epoch
    were relabeled for each reason."""
    k, d, n = len(starts), points.shape[1], len(points)
    N = [STARTING_COUNT] * k
    S = [STARTING_COUNT * c for c in starts]
    R = [0.0] * k
    U = [np.zeros(d) for _ in range(k)]
    u = list(axes)
    batches = len(orders) * math.ceil(n / batch_size)
    t = 0
    revivals = 0
    for epoch, order in enumerate(orders):
        given = {}                       # for each point: (the batch, its nearest center, its second-nearest)
        moves = []                       # (batch, revived, donor)
        for start in range(0, n, batch_size):
            step = peak_step * (FINAL_STEP_SHARE + (1 - FINAL_STEP_SHARE) * 0.5 * (1 + math.cos(math.pi * t / batches)))
            keep = 1 - step
            centers = [S[j] / N[j] for j in range(k)]
            new_count, new_sum = [0] * k, [np.zeros(d) for _ in range(k)]
            new_cost, new_spread = [0.0] * k, [np.zeros(d) for _ in range(k)]
            for i in order[start:start + batch_size]:
                x = points[i]
                first, second, d1, d2 = two_nearest(x, centers)
                given[i] = (t, first, second)
                new_count[first] += 1
                new_sum[first] = new_sum[first] + x
                new_cost[first] += d2 - d1
                y = x - centers[first]
                new_spread[first] = new_spread[first] + (u[first] @ y) * y
            for j in range(k):
                N[j] = keep * N[j] + step * new_count[j]
                S[j] = keep * S[j] + step * new_sum[j]
                R[j] = keep * R[j] + step * new_cost[j]
                U[j] = keep * U[j] + step * new_spread[j]
                if np.linalg.norm(U[j]) > 0:
                    u[j] = U[j] / np.linalg.norm(U[j])
            if (t + 1) % BATCHES_BETWEEN_REVIVALS == 0:
                median = float(np.median(R))
                candidates = [j for j in range(k) if R[j] == 0 or R[j] < USELESS_SHARE * median]
                donors = [j for j in range(k) if j not in candidates]
                candidates.sort(key=lambda j: R[j])
                donors.sort(key=lambda j: -np.linalg.norm(U[j]))
                for i, j in zip(candidates, donors):
                    length = np.linalg.norm(U[j])
                    if not (2 / math.pi) * length > R[i]:
                        break
                    center, shift = S[j] / N[j], math.sqrt(2 * length / (math.pi * N[j])) * u[j]
                    N[i] = N[j] = N[j] / 2
                    R[i] = R[j] = R[j] / 2
                    U[i] = U[j] = U[j] / 2
                    u[i] = u[j]
                    S[i], S[j] = N[i] * (center + shift), N[j] * (center - shift)
                    moves.append((t, i, j))
                    revivals += 1
            t += 1

    centers = [S[j] / N[j] for j in range(k)]
    moved_at = {revived: batch for batch, revived, donor in moves}          # the last time each was revived
    labels, reasons = np.empty(n, dtype=int), collections.Counter()
    for i, (batch, first, second) in given.items():
        if moved_at.get(first, -1) >= batch:
            if moved_at.get(second, -1) >= batch:
                labels[i] = two_nearest(points[i], centers)[0]
                reasons["both taken away"] += 1
            else:
                labels[i] = second
                reasons["taken away"] += 1
            continue
        labels[i] = first
        divisions = [m for m in moves if m[2] == first and m[0] >= batch]
        if divisions and moved_at[divisions[0][1]] == divisions[0][0]:
            revived = divisions[0][1]
            if squared_distance(points[i], centers[revived]) < squared_distance(points[i], centers[first]):
                labels[i] = revived
                reasons["divided"] += 1
    for j in range(k):
        if (labels == j).any():
            centers[j] = points[labels == j].mean(axis=0)
    return np.array(centers), labels, revivals, reasons


class EMeansTestCase(LispTestCase):
    def setUp(self):
        super().setUp()
        self.run_lisp('(load "e_means.lsp")')

    def vector(self, source):
        return np.array(self.run_lisp(source).items, dtype=float)

    def make_points(self, seed, count, groups, noise, dimensions=3):
        """A table named t of points in groups, with columns x0, x1, ...; also returned, as a numpy array."""
        random = np.random.default_rng(seed)
        middles = random.normal(0, 5, (groups, dimensions))
        points = middles[random.integers(0, groups, count)] + random.normal(0, noise, (count, dimensions))
        names = ["x%d" % j for j in range(dimensions)]
        self.run_lisp("(define t (make-table %s))" % " ".join(
            '"%s" #(%s)' % (name, " ".join(repr(float(x)) for x in points[:, j])) for j, name in enumerate(names)))
        self.run_lisp("(define names (list %s))" % " ".join('"%s"' % name for name in names))
        return points

    def centers(self, name, dimensions=3):
        return np.column_stack([self.vector('(table-column (clustering-centers %s) "x%d")' % (name, j))
                                for j in range(dimensions)])

    def compare_with_reference(self, points, k, epochs, batch_size, peak_step, seed):
        """Runs the library and the reference on the table t with the same random draws, and checks that they agree.
        The draws are repeated for the reference in the order e-means makes them. Returns the reference's reasons."""
        count, dimensions = points.shape
        self.run_lisp("(define c (e-means t names %d :epochs %d :batch-size %d :peak-step %r :seed %d))"
                      % (k, epochs, batch_size, peak_step, seed))
        self.run_lisp("(random-seed %d)" % seed)
        starts = points[self.vector("(e-means--shuffled-rows %d)" % count).astype(int)[:k]]
        axes = [self.vector("(random-normal-vector %d)" % dimensions) for _ in range(k)]
        axes = [a / np.linalg.norm(a) for a in axes]
        orders = [self.vector("(e-means--shuffled-rows %d)" % count).astype(int) for _ in range(epochs)]
        centers, labels, revivals, reasons = reference_e_means(points, starts, axes, orders, batch_size, peak_step)
        np.testing.assert_allclose(self.centers("c", dimensions), centers, rtol=1e-6, atol=1e-6)
        np.testing.assert_array_equal(self.vector("(clustering-labels c)") - 1, labels)
        self.assertEqual(self.run_lisp("(clustering-revivals c)"), revivals)
        return reasons


class TestAgainstTheReference(EMeansTestCase):
    def test_it_agrees_with_the_paper_written_out_point_by_point(self):
        reasons = collections.Counter()
        for seed, k, epochs, batch_size, peak_step in [(1, 12, 1, 16, 0.5), (2, 20, 2, 32, 0.8), (3, 8, 3, 50, 0.3),
                                                       (4, 25, 1, 8, 0.9), (5, 30, 1, 20, 0.6)]:
            with self.subTest(seed=seed):
                points = self.make_points(seed, 403, 10, 0.7)            # (403: the last batch of an epoch is a short one)
                reasons += self.compare_with_reference(points, k, epochs, batch_size, peak_step, seed)
        # The cases above must include every way that a point is relabeled, or they test less than they seem to.
        for reason in ["taken away", "both taken away", "divided"]:
            self.assertGreater(reasons[reason], 0, reason)

    def test_a_first_step_of_1_is_safe(self):
        """The whole moving average is then replaced by the first batch, with nothing left for a cluster it has no points of."""
        self.make_points(6, 300, 5, 0.5)
        self.run_lisp("(define c (e-means t names 15 :epochs 2 :batch-size 10 :peak-step 1))")
        self.assertTrue(np.isfinite(self.centers("c")).all())


class TestClusterings(EMeansTestCase):
    def test_well_separated_groups_are_found(self):
        self.make_points(7, 2000, 8, 0.1)
        self.run_lisp("(define c (e-means t names 8))")
        # Each coordinate is 0.1 from the middle of its group, so the squared distance is about 3 * 0.1^2.
        self.assertAlmostEqual(self.run_lisp("(clustering-loss c t)"), 0.03, delta=0.003)

    def test_revival_is_what_finds_them(self):
        self.make_points(7, 2000, 8, 0.1)
        self.assertGreater(self.run_lisp("(clustering-loss (e-means t names 8 :revive #f) t)"), 0.3)

    def test_three_epochs_do_as_well_as_lloyds_twenty_five(self):
        for seed in range(3):
            with self.subTest(seed=seed):
                self.make_points(seed, 3000, 60, 0.5, dimensions=6)
                ratio = self.run_lisp("(/ (clustering-loss (e-means t names 60 :seed %d) t)"
                                      "   (clustering-loss (lloyd-k-means t names 60 :seed %d) t))" % (seed, seed))
                self.assertLess(ratio, 1)

    def test_the_labels_and_the_centers_go_together(self):
        points = self.make_points(8, 500, 6, 0.5)
        for way in ["e-means", "lloyd-k-means"]:
            with self.subTest(way=way):
                self.run_lisp("(define c (%s t names 10))" % way)
                labels = self.vector("(clustering-labels c)")
                centers = self.centers("c")
                sizes = self.vector('(table-column (clustering-centers c) "size")')
                self.assertEqual(sizes.sum(), 500)
                for number in range(1, 11):
                    self.assertEqual((labels == number).sum(), sizes[number - 1])
                    if sizes[number - 1] > 0:
                        np.testing.assert_allclose(points[labels == number].mean(axis=0), centers[number - 1], atol=1e-9)

    def test_lloyds_loss_falls_every_epoch(self):
        self.make_points(9, 1000, 10, 1.0)
        losses = self.vector("(clustering-losses (lloyd-k-means t names 12))")
        self.assertTrue((np.diff(losses) <= 1e-9).all())

    def test_the_loss_is_the_average_squared_distance_to_the_nearest_center(self):
        points = self.make_points(10, 300, 5, 1.0)
        self.run_lisp("(define c (e-means t names 7))")
        centers = self.centers("c")
        expected = np.mean([min(squared_distance(p, c) for c in centers) for p in points])
        self.assertAlmostEqual(self.run_lisp("(clustering-loss c t)"), expected, places=9)

    def test_the_same_seed_gives_the_same_clusters(self):
        self.make_points(11, 400, 5, 1.0)
        first = self.vector("(clustering-labels (e-means t names 6 :seed 3))")
        np.testing.assert_array_equal(first, self.vector("(clustering-labels (e-means t names 6 :seed 3))"))
        self.assertFalse(np.array_equal(first, self.vector("(clustering-labels (e-means t names 6 :seed 4))")))

    def test_one_cluster_is_the_average_of_everything(self):
        points = self.make_points(12, 200, 3, 1.0)
        self.run_lisp("(define c (e-means t names 1))")
        np.testing.assert_allclose(self.centers("c")[0], points.mean(axis=0), atol=1e-9)

    def test_a_cluster_for_every_point(self):
        self.make_points(13, 20, 3, 1.0)
        self.run_lisp("(define c (e-means t names 20))")
        self.assertTrue(np.isfinite(self.centers("c")).all())

    def test_points_that_are_all_the_same(self):
        self.run_lisp('(define same (make-table "x" (make-vector 50 2.0)))')
        self.assertEqual(self.run_lisp("(clustering-loss (e-means same '(\"x\") 3) same)"), 0)


class TestSettings(EMeansTestCase):
    def test_the_step_falls_from_the_peak_to_a_tenth_of_it(self):
        self.assertAlmostEqual(self.run_lisp("(e-means--step 0.5 0 100)"), 0.5)
        self.assertAlmostEqual(self.run_lisp("(e-means--step 0.5 50 100)"), 0.5 * 0.55)
        self.assertAlmostEqual(self.run_lisp("(e-means--step 0.5 100 100)"), 0.05)

    def test_the_formulas(self):
        # A million points, 16,384 clusters, 3 epochs, 96 coordinates (the problem of the paper's Table 1).
        size = 0.035 * 16384 ** 0.13 * 1e6 ** 0.88 * 3 ** 0.81
        self.assertEqual(self.run_lisp("(e-means--choose-batch-size 1000000 16384 3 96)"), 2 ** round(math.log2(size)))
        self.assertEqual(self.run_lisp("(e-means--choose-batch-size 1000000 16384 3 16)"), 2 ** round(math.log2(size / 8)))
        self.assertAlmostEqual(self.run_lisp("(e-means--choose-peak-step 1000000 16384 3 65536)"),
                               min(1, 0.824 * 16384 ** -0.46 * 65536 ** 0.90 * 1e6 ** -0.45 * 3 ** -0.11))

    def test_the_batch_is_never_more_than_the_points_nor_the_step_more_than_1(self):
        self.assertEqual(self.run_lisp("(e-means--choose-batch-size 3 2 100 50)"), 3)
        self.assertEqual(self.run_lisp("(e-means--choose-peak-step 100 1 1 100)"), 1)

    def test_mistakes_are_explained(self):
        self.make_points(14, 10, 2, 1.0)
        self.assertRaisesRegex(Exception, "from 1 to the number of rows", self.run_lisp, "(e-means t names 11)")
        self.assertRaisesRegex(Exception, "from 1 to the number of rows", self.run_lisp, "(lloyd-k-means t names 0)")
        self.assertRaisesRegex(Exception, "epochs is a whole number", self.run_lisp, "(e-means t names 2 :epochs 1.5)")
        self.run_lisp('(define gap (make-table "x" #(1 2 nan 4)))')
        self.assertRaisesRegex(Exception, "missing a value", self.run_lisp, """(e-means gap '("x") 2)""")
