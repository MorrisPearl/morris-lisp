"""Matrices for the Lisp interpreter: multiply, transpose, invert, and solve equations.

A matrix is a list of its rows, each a vector (or a list) of numbers, all of
the same length. There is no special type for it, so a matrix prints as it
is written, and map, list-ref and vector-ref work on it:

  (define a '((2 1) (1 3)))
  (matrix-solve a (vector 5 10))        ; => #(1.0 3.0)

  (matrix-multiply a b)     the product; either one can be a vector
  (matrix-transpose a)      the rows made into columns
  (matrix-inverse a)        the matrix that, multiplied by a, gives the identity matrix
  (matrix-solve a b)        the x for which a times x is b
  (identity-matrix n)       n rows of n: 1 on the diagonal, and 0 elsewhere

The work is numpy's. (matrix-vector-product, in lisp_vector_math.py, is for a
neural net, which keeps a whole matrix in one flat vector to change it quickly.)
"""

import numpy as np

from lisp_core import LispError, LispVector, Pair, _brief, list_to_pairs, pairs_to_list
from lisp_vector_math import floats_of, is_number, to_vector

# The condition number of a matrix says how many times larger an error in what goes in can be when it comes out. Beyond this
# one, a 64-bit number's 16 digits are all used up by that, and the answer is only rounding error.
LARGEST_CONDITION_NUMBER = 1e15


def array_of(x, who):
    """A matrix (a list of rows) as a two-dimensional numpy array, or a vector (or a list of numbers) as a one-dimensional one."""
    if isinstance(x, LispVector):
        return floats_of(x, who)
    if not isinstance(x, Pair):
        raise LispError("%s: expected a matrix, a list of rows such as ((2 1) (1 3)), or a vector, not %s" % (who, _brief(x)))
    items = pairs_to_list(x)
    if all(is_number(item) for item in items):
        return np.array(items, dtype=float)
    rows = [row_of(item, who) for item in items]
    lengths = sorted({len(row) for row in rows})
    if len(lengths) > 1:
        raise LispError("%s: the rows of a matrix must all have the same length, and these have from %d to %d numbers"
                        % (who, lengths[0], lengths[-1]))
    return np.array(rows, dtype=float)


def row_of(row, who):
    """One row of a matrix, as a list or an array of numbers."""
    if isinstance(row, LispVector):
        return floats_of(row, who)
    if isinstance(row, Pair):
        numbers = pairs_to_list(row)
        if all(is_number(number) for number in numbers):
            return numbers
    raise LispError("%s: a row of a matrix is a vector or a list of numbers, not %s" % (who, _brief(row)))


def matrix_array_of(x, who):
    """array_of, for an argument that must be a matrix, not a vector."""
    array = array_of(x, who)
    if array.ndim != 2:
        raise LispError("%s: expected a matrix, a list of rows such as ((2 1) (1 3)), not one row of numbers" % who)
    return array


def lisp_value(array):
    """A numpy array as Lisp has it: a vector, or a list of rows, each a vector."""
    if array.ndim == 1:
        return to_vector(array)
    return list_to_pairs([to_vector(row) for row in array])


def shape_text(array):
    """The size of a matrix or a vector, for an error message."""
    if array.ndim == 1:
        return "a vector of %d" % len(array)
    return "%d by %d" % array.shape


def check_can_be_inverted(array, who):
    """An error unless the matrix is square, has no missing values, and has an inverse."""
    n_rows, n_columns = array.shape
    if n_rows != n_columns:
        raise LispError("%s: the matrix must be square, with as many rows as columns, and this one is %s" % (who, shape_text(array)))
    if not np.isfinite(array).all():
        raise LispError("%s: the matrix has a missing value (nan) or an infinite one in it" % who)
    if np.linalg.cond(array) > LARGEST_CONDITION_NUMBER:
        raise LispError("%s: the matrix is singular, so there is no single answer: one of its rows can be made from the others "
                        "(or so nearly that the answer would be only rounding error)" % who)


def matrix_multiply(a, b):
    """(matrix-multiply a b) -- the product of two matrices, each a list of
    rows: the number in row i and column j is row i of a times column j of b,
    added up. One of them can be a vector, and then so is the result: b, for
    a column, or a, for a row."""
    who = "matrix-multiply"
    left, right = array_of(a, who), array_of(b, who)
    if left.ndim == 1 and right.ndim == 1:
        raise LispError("matrix-multiply: one of the two must be a matrix, a list of rows (for two vectors, (vector-sum (* a b)) adds up the products)")
    if left.shape[-1] != right.shape[0]:
        raise LispError("matrix-multiply: these don't fit together: a is %s and b is %s, and a row of a must be as long as "
                        "a column of b" % (shape_text(left), shape_text(right)))
    return lisp_value(left @ right)


def matrix_transpose(a):
    """(matrix-transpose a) -- the matrix a, a list of rows, with its rows
    made into columns."""
    return lisp_value(matrix_array_of(a, "matrix-transpose").T)


def matrix_inverse(a):
    """(matrix-inverse a) -- the inverse of a square matrix, a list of rows:
    a times it is the identity matrix. A matrix that has none is an error. To
    solve equations, matrix-solve is quicker and more exact."""
    array = matrix_array_of(a, "matrix-inverse")
    check_can_be_inverted(array, "matrix-inverse")
    return lisp_value(np.linalg.inv(array))


def matrix_solve(a, b):
    """(matrix-solve a b) -- the x for which a times x is b: the solution of
    simultaneous equations, with a row of a, and a number of the vector b,
    for each equation. b can be a matrix too, each of its columns a problem
    of its own. Equations that don't have exactly one solution are an error."""
    who = "matrix-solve"
    coefficients, right_side = matrix_array_of(a, who), array_of(b, who)
    check_can_be_inverted(coefficients, who)
    if len(coefficients) != len(right_side):
        raise LispError("matrix-solve: there are %d equations (the rows of a), and %d right-hand sides (b)"
                        % (len(coefficients), len(right_side)))
    return lisp_value(np.linalg.solve(coefficients, right_side))


def identity_matrix(n):
    """(identity-matrix n) -- the matrix of n rows and n columns with 1 on
    the diagonal and 0 elsewhere: any matrix times it is unchanged."""
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        raise LispError("identity-matrix: expected a whole number of rows, 1 or more, not %s" % _brief(n))
    return lisp_value(np.eye(n))


BUILTINS = {
    "matrix-multiply": matrix_multiply,
    "matrix-transpose": matrix_transpose,
    "matrix-inverse": matrix_inverse,
    "matrix-solve": matrix_solve,
    "identity-matrix": identity_matrix,
}
