"""The core of the Lisp interpreter: the data types, the reader (text ->
Lisp data), the environment, the evaluator, and the printer (Lisp data ->
text). Everything else -- the built-in procedures, regression, charts,
SQLite, FRED, tastytrade, the Jupyter kernel -- is built on top of this module, and
this module imports none of them.

Sections, in order:
  Data types        Symbol, LispString, Keyword, Pair, LispVector, LispDate,
                    LispHashTable, LispStructType/LispStruct, Procedure,
                    Macro, LispError
  Reader            tokenize(), parse(), read_from(), atom()
  Environment       Env: name -> value bindings, with lexical scoping
  Call tracing      (verbose n) logging, and the Lisp-level stack traces
                    shown when an error escapes
  Evaluator         seval() and the special forms
  Generators        Generator, whose body is evaluated a part at a time
  Helpers           check_numbers(), check_vector_elements(), numeric_value()
  Printer           to_string(), to_display_string(), pretty_print_string()
  Debugging         breakpoints, the debug hook, and debug_repl()
  Running files     run_file()

HOW THE EVALUATOR WORKS: seval() does NOT use Python function recursion to
walk the Lisp expression tree. Instead it drives an explicit stack of
"control frames" (a plain Python list) in a loop, so deeply recursive Lisp
programs -- even non-tail-recursive ones -- are limited only by available
memory, not by Python's own recursion limit.

TAIL CALLS get more than that: a procedure call in TAIL POSITION -- the
last thing a function body does, including through if/let/let*/cond/and/
or/begin/dolist -- pushes the callee's body directly onto the SAME control
stack, with no leftover "resume the caller here" frame underneath. So a
tail-recursive loop runs in CONSTANT stack space: e.g.
`(define (count-down n) (if (= n 0) 'done (count-down (- n 1))))` uses the
same small, fixed amount of stack whether n is 10 or 10,000,000. A MACRO
call gets the same treatment: its expansion is pushed as a plain EVAL
frame rather than evaluated right away.

CAVEAT: that guarantee only covers ordinary `(f arg...)` calls. `(apply f
args)`, `(eval expr)`, `(load "file.lsp")`, a callback passed to `map`/
`filter`/`reduce`/`vector-map`/`vectors-map`, a generator that is asked for
its next value, and a macro transformer's own
body while it is building its expansion all call back into seval() with an
ordinary Python function call (see apply_proc()), so those paths are still
bounded by Python's recursion limit: PYTHON_RECURSION_LIMIT, below, which
is a few thousand of them, each inside another. A program that goes deeper
stops with a Lisp error that says so (see nested_too_deeply), and
catch-error doesn't catch it.
"""

import collections.abc
import datetime
import difflib
import inspect
import itertools
import os
import re
import time
import sys

import numpy as np    # LispVector's backing store -- see its class docstring


# How many Python calls can be in progress at once. Python's own limit is
# 1000, and one evaluation nested inside another (see CAVEAT, above) takes
# about six of them, so that a function that called itself through map could
# only go about 170 deep. With this limit it can go ten times as deep.
# seval() sets it each time an evaluation starts from the top, and not just
# once here, because other software sets it too: importing the notebook's
# widgets puts it at 3000.
PYTHON_RECURSION_LIMIT = 10000


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------

class Symbol(str):
    """A Lisp symbol. A str subclass, kept distinct from LispString so
    symbol? and string? can tell them apart."""
    pass


class LispString(str):
    """A Lisp string. A str subclass, kept distinct from Symbol."""
    pass


class Keyword(Symbol):
    """A keyword, e.g. :name (the colon is part of the stored name). Unlike
    a symbol, a keyword evaluates to itself, so keyword-argument calls such
    as (make-point :x 1) need no quoting."""
    pass


class UninternedSymbol(Symbol):
    """A symbol made by gensym, equal only to itself. An ordinary symbol with
    the same name -- one the reader made from text, or string->symbol made
    -- is a different symbol, so nothing a program says can refer to it by
    accident. (Common Lisp's gensym makes the same kind of symbol.) As a
    dictionary key, e.g. in an Env, it's found only by itself."""

    def __eq__(self, other):
        return self is other

    def __ne__(self, other):
        return self is not other

    def __hash__(self):
        return id(self)


class Pair:
    """A cons cell: the basic building block of Lisp lists."""
    __slots__ = ("car", "cdr")

    def __init__(self, car, cdr):
        self.car = car
        self.cdr = cdr

    def __eq__(self, other):
        """equal? for lists: the same elements, in the same order. Walks along
        the list in a loop, so a very long list doesn't use up Python's stack."""
        a, b = self, other
        while isinstance(a, Pair) and isinstance(b, Pair):
            if a is b:
                return True
            if not lisp_equal(a.car, b.car):
                return False
            a, b = a.cdr, b.cdr
        # One list ended (or has a dotted tail): equal only if the other did too.
        return not isinstance(a, Pair) and not isinstance(b, Pair) and lisp_equal(a, b)

    def __repr__(self):
        return to_string(self)


NIL = None  # represents the empty list '()


def lisp_equal(a, b):
    """Whether two Lisp values are equal (equal?). The same as Python's ==,
    except that #t and #f are equal only to themselves: Python counts True
    as the number 1 and False as 0, so True == 1, but (equal? #f 0) is #f.
    And a symbol is equal only to a symbol: symbols and strings are both
    Python strs, but (equal? 'a "a") is #f."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, Symbol) != isinstance(b, Symbol):
        return False
    return a == b


class LispVector:
    """A fixed-size, mutable vector of numbers, strings, and/or dates, e.g.
    #(1 2 3.5).

    `items` is a numpy array rather than a Python list, to save memory on
    large data (a million float32 values take 4 MB, versus about 32 MB as a
    Python list) and so the vector math builtins can use numpy.

    DTYPE POLICY: the three *_DTYPE attributes below set how every vector
    stores its numbers, and set_vector_precision() changes them. By default
    (double precision) a vector with a non-integer number is float64 and one
    of whole numbers int64: about 15 significant digits, enough for the cents
    of a balance in the billions. Single precision (float32, int32) keeps
    about 7 significant digits, which suits loan-level data with a great many
    rows, where a vector of a million numbers takes 4 MB and not 8. It applies
    to the vectors made afterwards; a vector keeps the dtype it was made with.
    A vector holding strings or dates is stored as Python objects.

    Two rules for code that uses `items`:
      1. Indexing a numeric array returns a numpy scalar (np.float32, ...),
         which the interpreter's isinstance(x, (int, float)) checks don't
         recognize. Convert one element with _lisp_scalar(), or a whole
         array with .tolist(). (So a value loses precision only once, when
         it's stored; arithmetic on it afterward is in full double precision.)
      2. A numpy slice is a view, not a copy. The constructor always copies
         what it's given, so no two vectors ever share storage."""

    FLOAT_DTYPE = np.float64     # any vector containing a non-integer number
    INT_DTYPE = np.int64         # an all-integer vector, not all 0/1
    BOOL_INT_DTYPE = np.int8     # an all-integer vector of ONLY 0 and/or 1

    def __init__(self, items):
        if isinstance(items, np.ndarray):
            self.items = items.copy()
        else:
            self.items = LispVector._infer_array(list(items))

    @staticmethod
    def _infer_array(items):
        """Build the numpy array for a new vector from a Python list of Lisp
        values, using the narrowest dtype that holds every value exactly:
        BOOL_INT_DTYPE if they're all 0 or 1, INT_DTYPE for other integers, and
        FLOAT_DTYPE if any is a float (5.0 counts as a float). Anything else --
        an empty list, a string or date, an integer too big for INT_DTYPE, or the
        unevaluated contents of a #(...) literal -- gets dtype=object."""
        if items and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in items):
            if all(isinstance(v, int) for v in items):
                dtype = (LispVector.BOOL_INT_DTYPE if all(v in (0, 1) for v in items)
                         else LispVector.INT_DTYPE)
            else:
                dtype = LispVector.FLOAT_DTYPE
            if all(_value_fits_dtype(v, dtype) for v in items):
                return np.array(items, dtype=dtype)
        return np.array(items, dtype=object)

    def __eq__(self, other):
        return isinstance(other, LispVector) and np.array_equal(self.items, other.items)

    def __repr__(self):
        return to_string(self)


VECTOR_PRECISIONS = {"double": (np.float64, np.int64), "single": (np.float32, np.int32)}


def vector_precision():
    """The name of the precision new vectors are made in: "double" or "single"."""
    for name, (float_dtype, _) in VECTOR_PRECISIONS.items():
        if LispVector.FLOAT_DTYPE == float_dtype:
            return name
    return "double"


def set_vector_precision(name):
    """Make the vectors made from now on "double" (float64, int64) or "single" (float32, int32) precision. Returns
    the name of the precision that was in force."""
    if name not in VECTOR_PRECISIONS:
        raise LispError("the precision of a vector is double or single, not %s" % (name,))
    before = vector_precision()
    LispVector.FLOAT_DTYPE, LispVector.INT_DTYPE = VECTOR_PRECISIONS[name]
    return before


def _lisp_scalar(x):
    """Convert one element of a vector's `items` into a plain Python value:
    a numpy scalar becomes an int or float, and anything else (such as a
    LispDate in an object array) is returned unchanged. A float32 becomes
    the float of its shortest decimal form -- 4.01, not the
    4.010000228881836 it would widen to -- which is also the closer value to
    the number that was originally stored."""
    if isinstance(x, np.float32):
        return float(str(x))
    return x.item() if isinstance(x, np.generic) else x


def _value_fits_dtype(x, dtype):
    """True if number x can be stored in a numpy array of this dtype
    exactly. Checked beforehand because numpy doesn't always complain:
    storing 0.5 in an integer array silently stores 0."""
    if dtype == object:
        return True
    if np.issubdtype(dtype, np.integer):
        if not isinstance(x, int):
            return False   # even 5.0 -- numpy would truncate a float
        info = np.iinfo(dtype)
        return info.min <= x <= info.max
    return isinstance(x, (int, float))   # a float dtype holds any number (perhaps rounded)


def _vector_widen_for(v, x):
    """Before storing x in vector v (vector-set!, vector-fill!), switch v to a
    wider dtype if its current one can't hold x exactly. This is needed
    because a vector's dtype comes from its initial contents -- e.g.
    (make-vector n 0) starts as a 1-byte integer array -- before the values
    it will eventually hold are known. The new dtype is chosen the same way
    as for a new vector, or dtype=object if even that can't hold x (a date,
    or a huge integer)."""
    if _value_fits_dtype(x, v.items.dtype):
        return
    new_dtype = LispVector._infer_array(v.items.tolist() + [x]).dtype
    if not _value_fits_dtype(x, new_dtype):
        new_dtype = object
    v.items = v.items.astype(new_dtype)


class LispDate:
    """A calendar date, e.g. (date 2020 1 15). Wraps a Python datetime.date."""

    def __init__(self, year, month, day):
        self.date = datetime.date(year, month, day)

    def __eq__(self, other):
        return isinstance(other, LispDate) and self.date == other.date

    def __hash__(self):
        # Dates never change once made, so they can be hash-table keys.
        return hash(self.date)

    def __lt__(self, other):
        return isinstance(other, LispDate) and self.date < other.date

    def __le__(self, other):
        return isinstance(other, LispDate) and self.date <= other.date

    def __gt__(self, other):
        return isinstance(other, LispDate) and self.date > other.date

    def __ge__(self, other):
        return isinstance(other, LispDate) and self.date >= other.date

    def __repr__(self):
        return self.date.isoformat()


class HashTableEntries(collections.abc.MutableMapping):
    """The entries of a hash table: a Python dict, except that a string and a
    symbol with the same letters are different keys, as they are in Lisp
    ("a" and 'a are not equal?). In Python both are str, so a plain dict would
    take them for the same key. Each key is stored under a pair of a word that
    says which it is and the key itself, next to its value; everything else
    (looking a key up, items(), keys(), len, ...) works as a dict's does."""

    def __init__(self, items=()):
        self.entries = {}       # (kind, key) -> (key, value)
        self.update(items)

    @staticmethod
    def stored_key(key):
        if isinstance(key, Symbol):
            return ("symbol", key)
        if isinstance(key, str):
            return ("string", key)
        return ("other", key)

    def __getitem__(self, key):
        return self.entries[HashTableEntries.stored_key(key)][1]

    def __setitem__(self, key, value):
        self.entries[HashTableEntries.stored_key(key)] = (key, value)

    def __delitem__(self, key):
        del self.entries[HashTableEntries.stored_key(key)]

    def __contains__(self, key):
        return HashTableEntries.stored_key(key) in self.entries

    def __iter__(self):
        return (key for key, value in self.entries.values())

    def __len__(self):
        return len(self.entries)


class LispHashTable:
    """A mutable hash table (make-hash-table, hash-table-*): a thin wrapper
    around a Python dict (HashTableEntries, which keeps "a" and 'a apart).
    Keys must be immutable Lisp values -- numbers, strings, symbols,
    keywords, or dates. Lists, vectors, structs and hash tables can change,
    so they can't be keys.

    Two hash tables are equal (equal?) if they have the same keys, and the
    values of each key are equal, whatever order the keys were added in, as
    two structs are equal if their slots are: so a hash table that is written
    out (write-to-string) and read back is equal to the one it was."""

    def __init__(self):
        self.table = HashTableEntries()

    def __eq__(self, other):
        return (isinstance(other, LispHashTable) and len(self.table) == len(other.table)
                and all(key in other.table and lisp_equal(value, other.table[key]) for key, value in self.table.items()))

    __hash__ = None     # (it can change, so it can't be a key: see above)

    def __repr__(self):
        return "#<hash-table %d entr%s>" % (len(self.table), "y" if len(self.table) == 1 else "ies")


class LispStructType:
    """The record type made by (defstruct name slot...) or
    (defstruct (name (:include parent)) slot...).

    `slots` is the complete, ordered list of (slot_name, default_expr)
    pairs: the parent's slots first (a child slot with the same name just
    replaces the parent's default), then the child's new ones. Everything
    that uses a struct type reads `slots`; only is_a() and call-super look at
    `parent`.

    `env` is the environment the defstruct was evaluated in, where call-super
    evaluates this type's slot defaults (the constructor evaluates them in a
    scope inside it).

    `required_methods` is the generic functions that an instance must have a
    method of, each with the name of the type whose defstruct says so (its
    :required-methods): the parent's first, then this type's own. Making an
    instance checks them (see check_required_methods)."""

    def __init__(self, name, own_slots, parent=None, env=None, own_required_methods=()):
        self.name = name              # Symbol
        self.env = env
        self.parent = parent          # LispStructType or None
        self.own_slots = own_slots    # this type's own slot declarations, unmerged
        self.slots = LispStructType._merge_slots(parent, own_slots)
        inherited = list(parent.required_methods) if parent is not None else []
        self.required_methods = inherited + [(method_name, name) for method_name in own_required_methods
                                             if all(method_name != required for required, _ in inherited)]

    @staticmethod
    def _merge_slots(parent, own_slots):
        if parent is None:
            return list(own_slots)
        own_by_name = dict(own_slots)
        merged = [(name, own_by_name.get(name, default)) for name, default in parent.slots]
        inherited_names = set(name for name, _ in parent.slots)
        merged.extend((name, default) for name, default in own_slots if name not in inherited_names)
        return merged

    def is_a(self, other_type):
        """True if this type is other_type, or includes it directly or through
        a chain of parents -- so an instance of this type can be used wherever
        other_type is expected."""
        t = self
        while t is not None:
            if t is other_type:
                return True
            t = t.parent
        return False

    def __repr__(self):
        return "#<struct-type %s>" % (self.name,)


class LispStruct:
    """An instance of a defstruct type: its type plus a dict of slot values.
    Two structs are equal if they have the same type and equal slot values."""

    def __init__(self, struct_type, values):
        self.struct_type = struct_type
        self.values = values        # dict: Symbol slot_name -> value

    def __eq__(self, other):
        return (isinstance(other, LispStruct)
                and self.struct_type is other.struct_type
                and all(lisp_equal(value, other.values.get(slot)) for slot, value in self.values.items()))

    def __repr__(self):
        return to_string(self)


def _date_from_pydate(pydate):
    """Wrap a Python datetime.date as a LispDate."""
    obj = LispDate.__new__(LispDate)
    obj.date = pydate
    return obj


def parse_date_text(text):
    """text as a LispDate if it's a date written YYYY-MM-DD, otherwise None."""
    text = str(text)
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        return None
    try:
        return LispDate(int(text[:4]), int(text[5:7]), int(text[8:]))
    except ValueError:
        return None


def date_argument(value, who, what):
    """A date argument -- a date, or YYYY-MM-DD text -- as a datetime.date."""
    if isinstance(value, LispDate):
        return value.date
    parsed = parse_date_text(value) if isinstance(value, str) else None
    if parsed is None:
        raise LispError("%s: %s must be a date, or YYYY-MM-DD text, not %s" % (who, what, _brief(value)))
    return parsed.date


class Procedure:
    """A user-defined function, made by `lambda` or `define`.

      params          the fixed parameter names
      optional_specs  the &optional parameters, as (name, default_expr) pairs
      rest_param      for a variadic procedure, the name bound to a list of the
                      extra arguments; otherwise None (see parse_params)
      keyword_specs   the &key parameters, as (name, default_expr) pairs
      body, env       the body expressions, and the environment it was defined in
      name            used to label it in traces and stack traces
      is_scope        True for the procedure a let turns into (a %scope-lambda). It's
                      a variable scope, not a real call, so traces leave it out.
      prints_by_name  True for a procedure that the interpreter made, rather than you:
                      a struct's constructor, or a lazy-load's stand-in for a library's
                      function. It prints as its name, #.make-point, since its code
                      isn't anything you wrote (and the constructor's has the struct's
                      type in it, which has no printed form). Others print as their
                      code, #.(lambda (x) ...): see to_string."""

    def __init__(self, params, body, env, rest_param=None, keyword_specs=None,
                 name=None, is_scope=False, optional_specs=None, prints_by_name=False):
        self.params = params      # list of Symbol FIXED parameter names
        self.optional_specs = optional_specs or []  # see parse_params()
        self.rest_param = rest_param
        self.keyword_specs = keyword_specs or []  # see parse_params()
        self.body = body          # list of body expressions
        self.env = env            # environment in which it was defined
        self.name = name
        self.is_scope = is_scope
        self.prints_by_name = prints_by_name

    def __repr__(self):
        return "#<procedure %s>" % (self.name,) if self.name is not None else "#<procedure>"


class Macro:
    """A macro, made by `defmacro`. It has the same parts as a Procedure,
    but when it's called, its parameters are bound to the call's UNEVALUATED
    argument expressions, and its body returns new code (the "expansion"),
    which is then evaluated in place of the call. See expand_macro()."""

    def __init__(self, params, body, env, rest_param=None, keyword_specs=None, name=None, optional_specs=None):
        self.params = params
        self.optional_specs = optional_specs or []  # see parse_params()
        self.rest_param = rest_param
        self.keyword_specs = keyword_specs or []  # see parse_params()
        self.body = body
        self.env = env
        self.name = name

    def __repr__(self):
        return "#<macro>"


class GenericFunction:
    """A function whose method is chosen by the type of its first argument (defgeneric, defmethod): each defmethod adds a
    method for a struct type, and calling the function runs the method of the type of the first argument, or if there is none, of
    the type it includes (see defstruct), and so on up; a method for any argument (the type t) is the last resort. Inside a method,
    (call-next-method) calls the method of the type that it extends.

    `methods` maps the name of a struct type (a type is found by its name, so that defining it again keeps its methods), or None
    for t, to the Procedure that is its method. `parameters` and `documentation` are what defgeneric was given, for help."""

    def __init__(self, name):
        self.name = name
        self.methods = {}
        self.parameters = NIL
        self.documentation = None

    def applicable(self, args):
        """The methods that apply to a call with these arguments, the most specific first."""
        if not args:
            raise LispError("%s: a generic function is called with at least one argument, whose type chooses the method"
                            % self.name)
        found = []
        if isinstance(args[0], LispStruct):
            struct_type = args[0].struct_type
            while struct_type is not None:
                method = self.methods.get(str(struct_type.name))
                if method is not None:
                    found.append(method)
                struct_type = struct_type.parent
        if None in self.methods:
            found.append(self.methods[None])
        if not found:
            what = ("a %s" % args[0].struct_type.name) if isinstance(args[0], LispStruct) else _brief(args[0])
            raise LispError("%s: there is no method for %s (it has methods for %s)"
                            % (self.name, what, ", ".join("t" if k is None else k for k in self.methods) or "nothing yet"))
        return found

    def __call__(self, *args):
        return apply_method(self.applicable(list(args)), list(args))

    def has_method_for(self, struct_type):
        """Whether a call whose first argument is of this struct type has a method: the type's own, or that of a type it
        includes, or the method for any argument (t)."""
        if None in self.methods:
            return True
        while struct_type is not None:
            if str(struct_type.name) in self.methods:
                return True
            struct_type = struct_type.parent
        return False

    def __repr__(self):
        return "#<generic-function %s>" % (self.name,)


def check_required_methods(struct_type, who):
    """An error, said by who (such as make-point), unless every generic function that the struct type requires -- its
    defstruct's :required-methods, and those of the types it includes -- has a method for it: so a type that is meant to be
    included, such as one that names a method every kind of it must have, cannot be made without one."""
    for method_name, required_by in struct_type.required_methods:
        generic = struct_type.env.lookup_or_none(method_name) if struct_type.env is not None else None
        if not isinstance(generic, GenericFunction):
            raise LispError("%s: a %s needs a method of %s (the defstruct of %s says so, with :required-methods), and %s is not a "
                            "generic function yet: define it with defgeneric or defmethod first"
                            % (who, struct_type.name, method_name, required_by, method_name))
        if not generic.has_method_for(struct_type):
            raise LispError("%s: a %s needs a method of %s (the defstruct of %s says so, with :required-methods), and %s has none "
                            "for %s or a type it includes: define one first, (defmethod %s ((x %s) ...) ...)"
                            % (who, struct_type.name, method_name, required_by, method_name, struct_type.name,
                               method_name, struct_type.name))


class LispError(Exception):
    """Raised for any error in a Lisp program: reading, evaluating, or in a builtin.

    `kind` names the kind of problem, for an error that a program may expect and get past, such as a web site that cannot be
    reached: (catch-error ... :only (network) ...) catches the errors of that kind and lets every other one pass on. It is None
    for the rest, which are mostly mistakes in a program. lisp_error_of_kind makes an error with a kind."""
    kind = None


# The kind of error of a web site that cannot be reached, or does not answer, or says it cannot answer now (its own trouble,
# or too many requests): a problem that a program may expect, and try again later or go on without. Every download raises it
# (see lisp_http.py, and Google, Schwab and tastytrade).
NETWORK = "network"

# The kind of error of text that stops in the middle of a form: a ( or a string that isn't closed yet. The console reads
# another line when it gets one.
UNFINISHED = "unfinished"


def lisp_error_of_kind(message, kind):
    """A LispError with this message, of this kind (a string such as NETWORK, or None)."""
    error = LispError(message)
    error.kind = kind
    return error


class LispThrow(BaseException):
    """Raised by (throw tag value) and caught by the matching (catch tag ...).
    It's a BaseException, not an Exception, because a throw isn't an error:
    catch-error, and any `except Exception` in a builtin, let it pass."""

    def __init__(self, tag, value):
        super().__init__(tag, value)
        self.tag = tag
        self.value = value


class Block:
    """One run of (block name body...), which is what (return-from name value) leaves. Each time that the form is evaluated
    there is a new Block, a variable of the body's scope (see block_variable). So a return-from finds the block that it is
    written in, even when another block with the same name is running: a function's own, when the function has called itself,
    or that of a loop in a function that is called with a lambda."""

    def __init__(self, name):
        self.name = name


class BlockReturn(BaseException):
    """Raised by (return-from name value), for the evaluator that is running the block to catch (see seval and unwind).
    Like LispThrow, it's a BaseException, not an Exception, because it isn't an error."""

    def __init__(self, block, value):
        super().__init__(block, value)
        self.block = block
        self.value = value


class LispAbort(BaseException):
    """Raised by (abort): abandon the whole computation and go back to the top
    level -- the REPL prompt, the Jupyter cell -- or, in a
    script, end the run. Like LispThrow it's a BaseException, not an Exception,
    so catch-error doesn't stop it; unwind-protect cleanups still run on the
    way out. Each top level catches it (lisp_interpreter.py,
    lisp_kernel.py)."""


def catch_tags_match(a, b):
    """Whether a throw to tag a is caught by a catch of tag b: the same
    object, or equal values of the same type (so 'done matches 'done, but 0
    doesn't match #f)."""
    return a is b or (type(a) is type(b) and a == b)


def throw_to(tag, value):
    """(throw tag [value]) -- see "catch" in eval_special_form."""
    if not any(frame[0] == 'CATCH' and catch_tags_match(tag, frame[1])
               for stack in reversed(_active_stacks) for frame in reversed(stack)):
        raise LispError("throw: nothing catches %s -- a throw must happen inside (catch %s ...)"
                        % (to_string(tag), to_string(tag)))
    raise LispThrow(tag, value)


# ---------------------------------------------------------------------------
# Tokenizer
# ---------------------------------------------------------------------------

# The escapes in a string: a backslash before one of these letters is that character. A backslash before the string's own
# quote mark (" or |) is the quote mark. A backslash before any other character is kept, as Python does, so that a
# regular expression such as "\d+" can be written as is.
STRING_ESCAPES = {'n': '\n', 't': '\t', 'r': '\r', 'f': '\f', '\\': '\\'}


def read_string(text, start, quote_mark):
    """The string whose opening quote mark (" or |) is at text[start]: its characters, with its escapes replaced, and
    where the text after its closing quote mark begins -- or None for that, if it is never closed."""
    characters = []
    i = start + 1
    while i < len(text) and text[i] != quote_mark:
        if text[i] == '\\' and i + 1 < len(text):
            following = text[i + 1]
            characters.append(quote_mark if following == quote_mark else STRING_ESCAPES.get(following, '\\' + following))
            i += 2
        else:
            characters.append(text[i])
            i += 1
    if i >= len(text):
        return "".join(characters), None
    return "".join(characters), i + 1


def end_of_block_comment(text, start):
    """Where the comment that starts at text[start] with #| ends: just after the |# that closes it. A comment can have others
    inside it, so that code with such comments can itself be commented out. None, if it is never closed."""
    depth = 0
    i = start
    while i < len(text):
        two_characters = text[i:i + 2]
        if two_characters == "#|":
            depth += 1
            i += 2
        elif two_characters == "|#":
            depth -= 1
            i += 2
            if depth == 0:
                return i
        else:
            i += 1
    return None


def tokenize(text):
    """Turn source text into a list of tokens, each a (token, line, start, end) tuple: the token's text; the number of the
    line it starts on (1 for the first), for error messages; and where in the text it starts and ends. A string's token is
    its characters between double quote marks, which is how atom() tells it from a symbol."""
    tokens = []
    i, n, line = 0, len(text), 1
    while i < n:
        c = text[i]
        if c == '\n':
            line += 1
            i += 1
        elif c in " \t\r":
            i += 1
        elif c == ';':                      # comment runs to end of line
            while i < n and text[i] != '\n':
                i += 1
        elif c == '#' and i + 1 < n and text[i + 1] == '|':     # a comment of any number of lines: #| ... |#
            after = end_of_block_comment(text, i)
            if after is None:
                raise lisp_error_of_kind("the comment that starts on line %d is never closed -- a |# is missing" % line,
                                         UNFINISHED)
            line += text.count('\n', i, after)
            i = after
        elif c == '#' and i + 1 < n and text[i + 1] == "'":
            tokens.append(("#'", line, i, i + 2))     # Common Lisp's way to name a function: #'car
            i += 2
        elif c == '#' and i + 2 < n and text[i + 1] in "Ss" and text[i + 2] == '(':
            tokens.append(("#S(", line, i, i + 3))    # start of a struct, as one prints: #S(point :x 1 :y 2)
            i += 3
        elif c == '#' and i + 2 < n and text[i + 1] in "Hh" and text[i + 2] == '(':
            tokens.append(("#H(", line, i, i + 3))    # start of a hash table, as one prints: #H(("a" . 1) ("b" . 2))
            i += 3
        elif c == '#' and i + 1 < n and text[i + 1] == '.':
            tokens.append(("#.", line, i, i + 2))     # a function, as one prints: #.(lambda (x) (* x 2)), or #.car
            i += 2
        elif c == '#' and i + 1 < n and text[i + 1] == '<':
            raise LispError("the #< on line %d begins something that can't be read: a value that is not data (a widget, a "
                            "database connection, a struct type, ...) prints as #<...>, which says what it is, but not how "
                            "to make it again" % line)
        elif c == '#' and i + 1 < n and text[i + 1] == '(':
            tokens.append(("#(", line, i, i + 2))     # start of a vector literal
            i += 2
        elif c in "()'`":
            tokens.append((c, line, i, i + 1))
            i += 1
        elif c == ',':
            if i + 1 < n and text[i + 1] == '@':
                tokens.append((',@', line, i, i + 2))
                i += 2
            else:
                tokens.append((',', line, i, i + 1))
                i += 1
        elif c in '"|':                     # a string, "..." or |...|
            characters, after = read_string(text, i, c)
            if after is None:
                raise lisp_error_of_kind("the string that starts on line %d is never closed -- a %s is missing" % (line, c),
                                         UNFINISHED)
            tokens.append(('"' + characters + '"', line, i, after))
            line += text.count('\n', i, after)
            i = after
        else:
            j = i
            while j < n and text[j] not in " \t\r\n()'\"`," and text[j] != ';':
                j += 1
            tokens.append((text[i:j], line, i, j))
            i = j
    return tokens


# ---------------------------------------------------------------------------
# Reader / Parser
# ---------------------------------------------------------------------------

class Tokens:
    """The tokens of some source text (see tokenize), and how far reading has got through them. literals_read counts the
    #S(...), #H(...) and #. read so far, so that parse can tell whether a form has one."""

    def __init__(self, text):
        self.items = tokenize(text)
        self.position = 0
        self.literals_read = 0

    def more(self):
        return self.position < len(self.items)

    def peek(self):
        """The next token's text, without moving past it."""
        return self.items[self.position][0]

    def take(self):
        """The next token, as a (token, line) pair, moving past it."""
        token, line, _, _ = self.items[self.position]
        self.position += 1
        return token, line

    def start_of(self, index):
        """Where in the text the token at index begins."""
        return self.items[index][2]

    def end_of(self, index):
        """Where in the text the token at index ends."""
        return self.items[index][3]


# A struct, a hash table and a function print in a way that reads back as them: #S(point :x 1 :y 2), #H(("a" . 1)) and
# #.(lambda (x) (* x 2)). The reader reads each as one of the three literals below. It has no environment, which a struct
# needs to find its type in, and a function to be made in, so what each is is made later, by resolve_literals: when the
# form that holds it is evaluated (see FormWithLiterals), or by read-from-string, which has the environment.

class StructLiteral:
    """#S(type :slot value ...), as the reader reads it: the name of a struct type, and slots with their values, which
    are data (they are not evaluated). See make_struct_from_literal."""

    def __init__(self, type_name, slot_values, line):
        self.type_name = type_name          # Symbol
        self.slot_values = slot_values      # [(Keyword, value)], in the order they were written
        self.line = line

    def __repr__(self):
        return "#S(%s%s)" % (self.type_name, "".join(" %s %s" % (key, to_string(value)) for key, value in self.slot_values))


class HashTableLiteral:
    """#H((key . value) ...), as the reader reads it: the entries of a hash table, as hash-table->alist gives them, in
    order. The keys and values are data (they are not evaluated). See make_hash_table_from_literal."""

    def __init__(self, entries, line):
        self.entries = entries              # [(key, value)], in the order they were written
        self.line = line

    def __repr__(self):
        return "#H(%s)" % " ".join(to_string(Pair(key, value)) for key, value in self.entries)


class FunctionLiteral:
    """#.x, as the reader reads it, where x is a lambda expression, (lambda (params...) body...), or the name of a
    function: the function that the lambda expression makes in the top-level environment, or the function that the
    name is bound to there. See make_function_from_literal."""

    def __init__(self, form, line):
        self.form = form                    # a Pair, (lambda ...), or a Symbol
        self.line = line

    def __repr__(self):
        return "#." + to_string(self.form)


LITERAL_TYPES = (StructLiteral, HashTableLiteral, FunctionLiteral)


class FormWithLiterals:
    """A top-level form with a #S(...), #H(...) or #. in it, as parse gives it: seval makes what they are (see
    resolve_literals) just before it evaluates it, after the forms before it have been evaluated -- so a #S(...) can
    follow, in the same file or the same cell, the defstruct of its type, as in Common Lisp, where a struct is made when
    it is read."""

    def __init__(self, form):
        self.form = form

    def __repr__(self):
        return to_string(self.form)


def make_struct_from_literal(literal, env):
    """The struct that #S(type :slot value ...) is: made by the type's constructor, make-<type>, with those slots, so that the
    slots it doesn't give have their defaults, and the type's :required-methods are checked. A #S(...) inside a value is
    made first."""
    struct_type = env.lookup_or_none(Symbol("%%struct-type-%s" % literal.type_name))
    if struct_type is None:
        raise LispError("#S(%s ...) on line %d: there is no struct type called %s (define it with defstruct, or load the file "
                        "that does, first)" % (literal.type_name, literal.line, literal.type_name))
    slot_names = set(str(slot_name) for slot_name, _ in struct_type.slots)
    arguments = []
    for key, value in literal.slot_values:
        if str(key)[1:] not in slot_names:
            raise LispError("#S(%s ...) on line %d: a %s has no slot called %s (its slots are %s)"
                            % (literal.type_name, literal.line, literal.type_name, str(key)[1:], ", ".join(sorted(slot_names))))
        arguments += [key, resolve_literals(value, env)]
    constructor = env.lookup_or_none(Symbol("make-%s" % literal.type_name))
    if not isinstance(constructor, Procedure):
        raise LispError("#S(%s ...) on line %d: make-%s, the constructor of %s, is not defined"
                        % (literal.type_name, literal.line, literal.type_name, literal.type_name))
    return apply_proc(constructor, arguments)


def make_hash_table_from_literal(literal, env):
    """The hash table that #H((key . value) ...) is, with its entries in the order they are written. A key or value
    that is written as a struct, a hash table or a function prints is made first. An error if a key is in it twice, or
    is one that hash-table-set! refuses."""
    table = LispHashTable()
    for key, value in literal.entries:
        key = resolve_literals(key, env)
        if isinstance(key, bool):
            raise LispError("#H(...) on line %d: #t and #f can't be hash-table keys -- use a number, string, symbol, "
                            "keyword, or date" % literal.line)
        try:
            already_in = key in table.table
        except TypeError:
            raise LispError("#H(...) on line %d: %s can't be a hash-table key (lists, vectors, structs and hash tables can't be)"
                            % (literal.line, _brief(key)))
        if already_in:
            raise LispError("#H(...) on line %d: the key %s is in it twice" % (literal.line, _brief(key)))
        table.table[key] = resolve_literals(value, env)
    return table


def top_level_env(env):
    """The top-level environment, the one that env is inside of (or env, if it is that one)."""
    while env.outer is not None:
        env = env.outer
    return env


def is_function(x):
    """Whether x is a function: one made by lambda or define, a generic function, or a builtin (a Python function)."""
    return isinstance(x, (Procedure, GenericFunction)) or inspect.isroutine(x)


def make_function_from_literal(literal, env):
    """The function that #.x is. For #.(lambda ...), the function that the lambda expression makes in the top-level
    environment: the same as the one it was printed from, unless that one was made inside a function or a let and used
    its variables (see closure_variables), whose values the printed code doesn't have. For #.name, the function that
    the name is bound to in the top-level environment."""
    top = top_level_env(env)
    if isinstance(literal.form, Symbol):
        value = top.lookup_or_none(literal.form)
        if value is None:
            raise LispError("#.%s on line %d: there is no function called %s (define it, or load the file that does, first)"
                            % (literal.form, literal.line, literal.form))
        if not is_function(value):
            raise LispError("#.%s on line %d: %s is %s, which is not a function"
                            % (literal.form, literal.line, literal.form, _brief(value)))
        return value
    return seval(resolve_literals(literal.form, env), top)


def resolve_literals(x, env):
    """x, with each #S(...), #H(...) and #. in it, at any depth (in a list, in a vector, as the value of a slot, or as a
    key or a value of a hash table), made into what it is: see make_struct_from_literal, make_hash_table_from_literal
    and make_function_from_literal. What has none in it is returned as it is."""
    if isinstance(x, FormWithLiterals):
        return resolve_literals(x.form, env)
    if isinstance(x, StructLiteral):
        return make_struct_from_literal(x, env)
    if isinstance(x, HashTableLiteral):
        return make_hash_table_from_literal(x, env)
    if isinstance(x, FunctionLiteral):
        return make_function_from_literal(x, env)
    if isinstance(x, Pair):
        items, p = [], x
        while isinstance(p, Pair):                  # (along the list, not down it: a long list is not a deep one)
            items.append(p.car)
            p = p.cdr
        made = [resolve_literals(item, env) for item in items]
        tail = resolve_literals(p, env)
        if tail is p and all(new is old for new, old in zip(made, items)):
            return x
        result = tail
        for item in reversed(made):
            result = Pair(item, result)
        return result
    if isinstance(x, LispVector) and x.items.dtype == object:
        items = list(x.items)
        made = [resolve_literals(item, env) for item in items]
        return x if all(new is old for new, old in zip(made, items)) else LispVector(made)
    return x


def parse(text):
    """Parse source text into top-level Lisp expressions, one at a time. (A
    generator, so a file's forms before a missing or extra parenthesis still
    get run. A string that is never closed is found before any form is read.)
    A form with a #S(...), #H(...) or #. in it is given as a FormWithLiterals,
    whose structs, hash tables and functions seval makes when it evaluates it."""
    tokens = Tokens(text)
    while tokens.more():
        literals_before = tokens.literals_read
        form = read_from(tokens)
        yield form if tokens.literals_read == literals_before else FormWithLiterals(form)


def read_from(tokens):
    """Read one expression from tokens (a Tokens), and move past it."""
    token, line = tokens.take()
    if token == "(":
        items = []
        tail = NIL
        while tokens.more() and tokens.peek() != ")":
            if tokens.peek() == ".":
                tokens.take()  # consume '.'
                if not tokens.more() or tokens.peek() == ")":
                    raise LispError("the list that starts on line %d has nothing after its dot" % line)
                tail = read_from(tokens)   # the dotted tail -- e.g. (a b . c)
                if tokens.more() and tokens.peek() != ")":
                    raise LispError("the list that starts on line %d has more than one thing after its dot" % line)
                break
            items.append(read_from(tokens))
        if not tokens.more():
            raise lisp_error_of_kind("missing ')': the ( on line %d is never closed" % line, UNFINISHED)
        tokens.take()  # discard ")"
        result = tail
        for item in reversed(items):
            result = Pair(item, result)
        return result
    elif token == "#(":
        items = []
        while tokens.more() and tokens.peek() != ")":
            items.append(read_from(tokens))
        if not tokens.more():
            raise lisp_error_of_kind("missing ')': the #( on line %d is never closed" % line, UNFINISHED)
        tokens.take()  # discard ")"
        return LispVector(items)
    elif token == "#S(":
        items = []
        while tokens.more() and tokens.peek() != ")":
            items.append(read_from(tokens))
        if not tokens.more():
            raise lisp_error_of_kind("missing ')': the #S( on line %d is never closed" % line, UNFINISHED)
        tokens.take()  # discard ")"
        if not items or not isinstance(items[0], Symbol) or isinstance(items[0], Keyword):
            raise LispError("#S( on line %d: a struct is written #S(type :slot value ...), with the name of its type first" % line)
        if len(items) % 2 != 1 or not all(isinstance(key, Keyword) for key in items[1::2]):
            raise LispError("#S(%s ...) on line %d: after the type come slots and their values, :slot value ..., such as "
                            "#S(point :x 1 :y 2)" % (items[0], line))
        tokens.literals_read += 1
        return StructLiteral(items[0], list(zip(items[1::2], items[2::2])), line)
    elif token == "#H(":
        entries = []
        while tokens.more() and tokens.peek() != ")":
            entry = read_from(tokens)
            if not isinstance(entry, Pair):
                raise LispError("#H( on line %d: a hash table is written #H((key . value) ...), a pair for each entry, as "
                                "hash-table->alist gives them, such as #H((\"a\" . 1) (\"b\" . 2)) -- and %s is not a pair"
                                % (line, to_string(entry)))
            entries.append((entry.car, entry.cdr))
        if not tokens.more():
            raise lisp_error_of_kind("missing ')': the #H( on line %d is never closed" % line, UNFINISHED)
        tokens.take()  # discard ")"
        tokens.literals_read += 1
        return HashTableLiteral(entries, line)
    elif token == "#.":
        if not tokens.more():
            raise lisp_error_of_kind("nothing follows the #. on line %d" % line, UNFINISHED)
        form = read_from(tokens)
        is_name = isinstance(form, Symbol) and not isinstance(form, Keyword)
        is_lambda = isinstance(form, Pair) and isinstance(form.car, Symbol) and form.car == "lambda"
        if not (is_name or is_lambda):
            raise LispError("#.%s on line %d: #. is followed by a function, as one prints: a lambda expression, "
                            "(lambda (x) ...), or the name of a function. (In Common Lisp, #. runs what follows it as it "
                            "is read; here, reading runs nothing.)" % (to_string(form), line))
        tokens.literals_read += 1
        return FunctionLiteral(form, line)
    elif token == ")":
        raise LispError("unexpected ')' on line %d -- there are more )s than (s before it" % line)
    elif token in ("'", "`", ",", ",@", "#'"):
        if not tokens.more():
            raise lisp_error_of_kind("nothing follows the %s on line %d" % (token, line), UNFINISHED)
        if token == "#'":
            return read_from(tokens)        # (functions and variables share their names here, so #'car is just car)
        name = {"'": "quote", "`": "quasiquote", ",": "unquote", ",@": "unquote-splicing"}[token]
        return list_to_pairs([Symbol(name), read_from(tokens)])
    else:
        return atom(token)


# A word written as a date prints, 2026-11-20, is read as that date, so that a date that is written out reads back as a date.
DATE_WORD = re.compile(r"\d{4}-\d{2}-\d{2}$")


def atom(token):
    """Convert a single token into a number, string, boolean, date (a word such as 2026-11-20), or symbol."""
    if token.startswith('"') and token.endswith('"'):
        return LispString(token[1:-1])
    if token == "#t":
        return True
    if token == "#f":
        return False
    if token.startswith(":") and len(token) > 1:
        return Keyword(token)
    try:
        return int(token)
    except ValueError:
        pass
    try:
        return float(token)
    except ValueError:
        pass
    if DATE_WORD.match(token):
        date = parse_date_text(token)
        if date is None:
            raise LispError("%s is written as a date, year-month-day, but there is no such date" % token)
        return date
    return Symbol(token)


# ---------------------------------------------------------------------------
# Conversions between Python lists and Lisp (Pair-based) lists
# ---------------------------------------------------------------------------

def list_to_pairs(items):
    result = NIL
    for item in reversed(items):
        result = Pair(item, result)
    return result


def pairs_to_list(p):
    items = []
    while isinstance(p, Pair):
        items.append(p.car)
        p = p.cdr
    return items


def check_name(name):
    """Raise a clear error unless name can be a variable's name: a symbol,
    but not a keyword, and not the name of a special form. Catches
    (define nan 5), which would otherwise bind nothing useful, since the
    reader turns nan, inf, and infinity into numbers. And catches a variable
    or parameter called if, or quote: (if a b c) would still be the special
    form, whatever the variable held, so the name could only confuse."""
    if isinstance(name, Symbol) and name in SPECIAL_FORMS:
        raise LispError("%s can't be used as a name -- it is a special form, a part of the language itself" % name)
    if isinstance(name, Symbol) and not isinstance(name, Keyword):
        return
    note = " (nan, inf, and infinity are read as numbers)" if isinstance(name, float) else ""
    raise LispError("%s can't be used as a name -- a name must be a symbol%s" % (to_string(name), note))


def warn_if_builtin(name, env, who):
    """Write a warning if name is a built-in function in env, the scope where
    `who` (define, set!, or defmacro) is about to give it a new value. Only
    the global scope has the built-in functions, so this is for
    (define count 0) at the top level, and not for a parameter or a local
    variable called count, which only hides the function inside its own
    procedure.

    Why warn: the standard macros and the libraries are Lisp code that calls
    the built-in functions by name. After (define car 5), let* stops with
    "not a procedure: 5", which says nothing about what went wrong. It is
    a warning and not an error because replacing a built-in function can be
    what is wanted: a test puts a stand-in in place of a function that
    downloads. The warning comes once: after it, the name is no longer a
    built-in function's."""
    if name in env and is_builtin(env[name]):
        _trace_write(env, "Warning: %s: %s is a built-in function, and this gives the name a new value. The standard "
                          "macros and the libraries that call %s will get the new value too, so unless you mean to "
                          "replace the function, choose another name." % (who, name, name))


def is_builtin(value):
    """Whether a value is one of the built-in functions: a Python function that make_global_env gave a Lisp name."""
    return callable(value) and not isinstance(value, (Procedure, Macro, GenericFunction)) and value in builtin_names


LAMBDA_LIST_MARKERS = (Symbol("&optional"), Symbol("&rest"), Symbol("&body"), Symbol("&key"))


def parse_param_spec(spec):
    """One &optional or &key parameter -- `x` or `(x default)` -- as (name, default_expr or None)."""
    if isinstance(spec, Pair):
        check_name(spec.car)
        if not (spec.cdr is NIL or (isinstance(spec.cdr, Pair) and spec.cdr.cdr is NIL)):
            raise LispError("a parameter with a default is (name default), not %s" % to_string(spec))
        return spec.car, (spec.cdr.car if spec.cdr is not NIL else None)
    check_name(spec)
    return spec, None


def parse_params(params_expr):
    """Split a lambda/define/defmacro parameter list into
    (fixed_names, optional_specs, rest_name_or_None, keyword_specs):

      (a b c)               three fixed parameters
      (a b &optional c (d 10))
                            a and b fixed; c and d may be left off: c is then '(), and
                            d is 10 (the default can use the parameters before it)
      (a b . rest)          a and b fixed; rest gets a list of any extra arguments
      (a b &rest rest)      the same, written as Common Lisp does (&body is the same)
      args                  (a bare symbol) every argument, as a list
      (a b &key c (d 10))   a and b fixed; c and d are keyword parameters, passed
                            as :c value :d value in any order. c defaults to '(),
                            d to 10.

    The parts come in that order; &optional can be followed by a rest parameter or by
    &key, but a rest parameter and &key can't be combined. Env.__init__ does the
    binding when the procedure is called."""
    if isinstance(params_expr, Symbol):
        check_name(params_expr)
        return [], [], params_expr, []
    fixed, optional_specs = [], []
    p = params_expr
    while isinstance(p, Pair) and p.car not in LAMBDA_LIST_MARKERS:
        check_name(p.car)
        fixed.append(p.car)
        p = p.cdr
    if isinstance(p, Pair) and p.car == Symbol("&optional"):
        p = p.cdr
        while isinstance(p, Pair) and p.car not in LAMBDA_LIST_MARKERS:
            optional_specs.append(parse_param_spec(p.car))
            p = p.cdr
    if isinstance(p, Pair) and p.car in (Symbol("&rest"), Symbol("&body")):
        if not (isinstance(p.cdr, Pair) and p.cdr.cdr is NIL):
            raise LispError("%s must be followed by one name, the list of the extra arguments, and nothing else"
                            % p.car)
        check_name(p.cdr.car)
        return fixed, optional_specs, p.cdr.car, []
    if isinstance(p, Pair) and p.car == Symbol("&key"):
        keyword_specs = []
        p = p.cdr
        while isinstance(p, Pair):
            if p.car in LAMBDA_LIST_MARKERS:
                raise LispError("%s is out of place in a parameter list: they come in the order "
                                "&optional, then &rest or &key" % p.car)
            keyword_specs.append(parse_param_spec(p.car))
            p = p.cdr
        return fixed, optional_specs, None, keyword_specs
    if p is NIL:
        return fixed, optional_specs, None, []
    if isinstance(p, Pair):
        raise LispError("%s is out of place in a parameter list: they come in the order "
                        "&optional, then &rest or &key" % p.car)
    check_name(p)
    return fixed, optional_specs, p, []


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------

class Env(dict):
    """The name -> value bindings of one scope, plus a link to the enclosing
    scope (`outer`). The chain of Envs follows how the code is nested, not
    how calls are nested, so it stays short even in deep recursion.

    trace_emit is set only on a global environment (by make_global_env): the
    function that writes verbose-mode trace lines."""

    trace_emit = None

    def __init__(self, params=(), args=(), outer=None, rest_param=None,
                 keyword_specs=None, default_eval=None, optional_specs=None):
        """Bind a call's arguments to its parameters.

        `params` are the fixed parameter names, which take the first arguments.
        Then come the optional_specs: each takes the next argument if there is
        one, and otherwise default_eval(default_expr, self) -- or '() if it has
        no default. After those, with rest_param, any extra arguments are
        bound to it as a list; with keyword_specs, the arguments that are left
        must be :name value pairs, and a keyword parameter that isn't passed
        gets its default in the same way; with neither, there must be no more
        arguments. default_eval is eval_default for a procedure call (defaults
        are evaluated) and raw_default for a macro (defaults stay as code)."""
        super().__init__()
        self.outer = outer
        params = list(params)
        args = list(args)
        optional_specs = optional_specs or []
        n_fixed = len(params)
        n_positional = n_fixed + len(optional_specs)
        open_ended = bool(keyword_specs) or rest_param is not None
        if len(args) < n_fixed:
            raise LispError("expected %s%s, got %d"
                            % ("at least " if open_ended or optional_specs else "", plural(n_fixed, "argument"), len(args)))
        for p, a in zip(params, args[:n_fixed]):
            self[p] = a
        given = args[n_fixed:n_positional]
        for place, (name, default_expr) in enumerate(optional_specs):
            if place < len(given):
                self[name] = given[place]
            elif default_expr is not None:
                self[name] = default_eval(default_expr, self)
            else:
                self[name] = NIL
        tail = args[n_positional:]
        if keyword_specs:
            if len(tail) % 2 != 0:
                raise LispError(
                    "keyword arguments must come in :key value pairs, got a "
                    "trailing unpaired argument: %r" % (tail[-1],))
            supplied = {}
            for i in range(0, len(tail), 2):
                k, v = tail[i], tail[i + 1]
                if not isinstance(k, Keyword):
                    raise LispError("expected a keyword (e.g. :name), got %r" % (k,))
                supplied[Symbol(str(k)[1:])] = v
            for name, default_expr in keyword_specs:
                if name in supplied:
                    self[name] = supplied.pop(name)
                elif default_expr is not None:
                    self[name] = default_eval(default_expr, self)
                else:
                    self[name] = NIL
            if supplied:
                raise LispError(
                    "unknown keyword argument(s): %s"
                    % ", ".join(":%s" % n for n in supplied))
        elif rest_param is not None:
            self[rest_param] = list_to_pairs(tail)
        elif tail:
            how_many = ("%d to %d arguments" % (n_fixed, n_positional)) if optional_specs else plural(n_fixed, "argument")
            raise LispError("expected %s, got %d" % (how_many, len(args)))

    def find(self, name):
        """The innermost Env in which `name` is bound; an error if there's none, which suggests the names it may be a
        mistyping of, or for Common Lisp's nil, what to write here."""
        e = self
        while e is not None:
            if name in e:
                return e
            e = e.outer
        if name == "nil":
            raise LispError("unbound symbol: nil -- write #f for false, or '() for the empty list. (In Common Lisp nil is both; "
                            "here they are two different things, and only #f counts as false.)")
        if name == "yield":
            raise LispError("unbound symbol: yield -- (yield value) gives a value from a generator, so it must be written "
                            "inside its (define-generator ...) or (generator ...), and not in another function that it calls. "
                            "(The yield of a bond is (bond-yield price periods-per-year cashflows).)")
        raise LispError("unbound symbol: %s%s" % (name, self.suggestion_for(name)))

    def suggestion_for(self, name):
        """" -- did you mean table-head?", naming up to three bound names that are spelled nearly as name is, or ""
        if none is. Names that begin with % or have -- in them, a library's own, are left out unless name does too."""
        hidden = name.startswith("%") or "--" in name
        names = set()
        e = self
        while e is not None:
            names.update(str(key) for key in e if isinstance(key, str))
            e = e.outer
        if not hidden:
            names = {other for other in names if not other.startswith("%") and "--" not in other}
        close = difflib.get_close_matches(str(name), names, n=3, cutoff=0.8)
        return " -- did you mean %s?" % " or ".join(close) if close else ""

    def lookup_or_none(self, name):
        """The value of `name`, or None if it isn't bound anywhere. Used to
        check whether an operator names a macro, without raising an error."""
        e = self
        while e is not None:
            if name in e:
                return e[name]
            e = e.outer
        return None


def eval_default(expr, env):
    """How a procedure call fills in a missing keyword argument: evaluate the
    default expression in the new call environment. (See Env.__init__.)"""
    return seval(expr, env)


def raw_default(expr, env):
    """How a macro call fills in a missing keyword argument: use the default
    expression as-is, since macro arguments are unevaluated code."""
    return expr


# ---------------------------------------------------------------------------
# Call tracing and Lisp-level stack traces
# ---------------------------------------------------------------------------
#
# Every call of a user-defined procedure (or macro transformer) leaves a
# ('CALL', proc, args, tails) frame on the evaluator's control stack --
# see seval(). That gives two debugging aids:
#
#   VERBOSE MODE -- (verbose n) -- logs calls as they happen:
#       0 off (the default), 1 procedure names, 2 also arguments and
#       return values, 3 also macro expansions.
#     Lines are indented by call depth; a tail call is marked >> not >.
#     Output goes wherever display output goes.
#
#   STACK TRACES -- when an error escapes, seval() copies the CALL frames
#     into the exception (exc.lisp_trace), so the REPL, batch mode,
#     and Jupyter can show the chain of calls that led to the error.
#     (backtrace) shows the current chain without an error.
#
# A tail call REPLACES its caller's CALL frame (that's what keeps a tail call
# constant-space), so a caller that tail-called its way out isn't listed.
# The replacing frame counts them instead, shown as "[+N tail calls]".
# let/let*/dolist scopes (Procedure.is_scope) aren't calls and get no frame.

VERBOSE_OFF, VERBOSE_CALLS, VERBOSE_ARGS, VERBOSE_MACROS = 0, 1, 2, 3
_verbose_level = 0      # current verbosity; change ONLY via set_verbose_level()
_call_depth = 0         # nesting depth of traced calls, for indentation
_macros_expanding = 0   # how many macros are building their expansions right now

TRACE_MAX_FRAMES = 40   # a longer stack trace keeps the outermost 10 and innermost 30
_BRIEF_MAX_ITEMS = 6    # list/vector elements shown before "..."
_BRIEF_FIRST_ITEMS = 3  # the elements of a longer vector, or the entries of a bigger hash table, shown before "... n=<how many>"
_BRIEF_MAX_DEPTH = 3    # nesting shown before "(...)"
_BRIEF_MAX_STRING = 40  # string characters shown before "..."


def set_verbose_level(level):
    """Set the verbosity -- 0, 1, 2, 3, or #f/#t for 0/1 -- and return the
    previous level, so the caller can restore it."""
    global _verbose_level, _call_depth
    if level is True:
        level = VERBOSE_CALLS
    elif level is False:
        level = VERBOSE_OFF
    if isinstance(level, bool) or not isinstance(level, int) or not VERBOSE_OFF <= level <= VERBOSE_MACROS:
        raise LispError("verbose: level must be 0, 1, 2, 3, #f, or #t, got %s" % (to_string(level),))
    previous = _verbose_level
    _verbose_level = level
    _call_depth = 0
    return previous


def get_verbose_level():
    """The current verbosity level (0-3) -- see set_verbose_level()."""
    return _verbose_level


def _initial_verbose_level():
    """The LISP_VERBOSE environment variable, if it holds 0-3."""
    text = os.environ.get("LISP_VERBOSE", "").strip()
    return int(text) if text in ("0", "1", "2", "3") else 0


_verbose_level = _initial_verbose_level()


def _brief(x, depth=0):
    """A short rendering of a value for trace lines. Unlike to_string(), it
    never walks all of a big list or vector, so tracing stays cheap."""
    if x is True:
        return "#t"
    if x is False:
        return "#f"
    if x is NIL:
        return "()"
    if isinstance(x, LispString):
        text = str(x)
        return '"%s"' % (text if len(text) <= _BRIEF_MAX_STRING else text[:_BRIEF_MAX_STRING] + "...")
    if isinstance(x, Pair):
        if depth >= _BRIEF_MAX_DEPTH:
            return "(...)"
        parts, p = [], x
        while isinstance(p, Pair) and len(parts) < _BRIEF_MAX_ITEMS:
            parts.append(_brief(p.car, depth + 1))
            p = p.cdr
        if isinstance(p, Pair):
            parts.append("...")
        elif p is not NIL:
            parts.append(". " + _brief(p, depth + 1))
        return "(" + " ".join(parts) + ")"
    if isinstance(x, LispVector):
        n = len(x.items)
        if n <= _BRIEF_MAX_ITEMS:
            return "#(" + " ".join(to_string(item) for item in x.items) + ")"
        return "#(" + " ".join(to_string(item) for item in x.items[:_BRIEF_FIRST_ITEMS]) + " ... n=%d)" % n
    if isinstance(x, LispStruct):
        if depth >= _BRIEF_MAX_DEPTH:
            return "#S(%s ...)" % (x.struct_type.name,)
        slots = x.struct_type.slots
        parts = ["%s %s" % (Keyword(":" + str(name)), _brief(x.values.get(name), depth + 1))
                 for name, _ in slots[:4]]
        if len(slots) > 4:
            parts.append("...")
        return "#S(%s%s)" % (x.struct_type.name, "".join(" " + part for part in parts))
    if isinstance(x, LispHashTable):
        if depth >= _BRIEF_MAX_DEPTH:
            return "#H(...)"
        n = len(x.table)
        if n <= _BRIEF_MAX_ITEMS:
            return "#H(" + " ".join(_brief(Pair(key, value), depth + 1) for key, value in x.table.items()) + ")"
        first = itertools.islice(x.table.items(), _BRIEF_FIRST_ITEMS)
        return "#H(" + " ".join(_brief(Pair(key, value), depth + 1) for key, value in first) + " ... n=%d)" % n
    if isinstance(x, (Procedure, Macro)):
        return repr(x)          # (by its name, #<procedure f>: its code would make an error message long)
    if isinstance(x, LispDate):
        return to_string(x)
    text = str(x)
    return text if len(text) <= 60 else text[:57] + "..."


def _proc_name(proc):
    name = getattr(proc, "name", None)
    if name is not None:
        return str(name)
    return "<macro>" if isinstance(proc, Macro) else "<lambda>"


def _call_text(proc, args, with_args=True):
    """`(name arg...)`, or just `name`, for one call. A macro's arguments
    are its unevaluated source expressions."""
    if not with_args:
        return _proc_name(proc)
    return "(" + " ".join([_proc_name(proc)] + [_brief(a) for a in args]) + ")"


def _trace_write(env, text):
    """Write one trace line wherever `env`'s display output goes (the
    global environment's trace_emit), or to stderr if there's nowhere."""
    while env is not None:
        emit = env.trace_emit
        if emit is not None:
            emit(text + "\n")
            return
        env = env.outer
    sys.stderr.write(text + "\n")


def _trace_enter(proc, args, is_tail):
    """Log the start of a call. A tail call takes the place of the call it
    ends, so it's indented at that call's depth instead of one deeper. Calls a
    macro makes while it builds its expansion aren't logged: they're the
    macro's work, not the program's (level 3 shows the expansion instead)."""
    global _call_depth
    if _macros_expanding:
        return
    indent = "  " * (max(0, _call_depth - 1) if is_tail else _call_depth)
    _trace_write(proc.env, "%s%s %s" % (
        indent, ">>" if is_tail else ">",
        _call_text(proc, args, _verbose_level >= VERBOSE_ARGS)))
    if not is_tail:
        _call_depth += 1


def _trace_leave(proc, args, tails, value):
    """A call returned `value`: undo its indentation and, at level 2+, log it."""
    global _call_depth
    if _macros_expanding:
        return
    _call_depth = max(0, _call_depth - 1)
    if _verbose_level >= VERBOSE_ARGS:
        note = "  [after %d tail call%s]" % (tails, "" if tails == 1 else "s") if tails else ""
        _trace_write(proc.env, "%s< %s => %s%s" % (
            "  " * _call_depth, _call_text(proc, args), _brief(value), note))


def _trace_macro_expansion(macro, form, expansion):
    _trace_write(macro.env, "%s~ %s => %s" % ("  " * _call_depth, _brief(form), _brief(expansion)))


def _stack_calls(control_stack):
    """Every call in progress on one control stack, innermost first, as
    (proc, args, tails, rejected) tuples."""
    return [(f[1], f[2], f[3], False) for f in reversed(control_stack) if f[0] == 'CALL' or f[0] == 'MCALL']


_active_stacks = []     # the control stack of every seval() currently running, outermost first


def _current_calls():
    """Every call in progress right now, innermost first -- across all the
    evaluators running (a map callback, a macro transformer, eval, ... each
    run in a nested seval with its own stack). This is what (backtrace) shows."""
    calls = []
    for stack in reversed(_active_stacks):
        calls.extend(_stack_calls(stack))
    return calls


def _record_rejected_call(exc, proc, args):
    """Add a call whose arguments couldn't be bound (wrong count, unknown
    keyword, ...) to exc's trace. The error is about that call, but it never
    got a frame of its own, so it wouldn't otherwise appear."""
    trace = getattr(exc, "lisp_trace", None)
    if trace is None:
        try:
            trace = exc.lisp_trace = []
        except AttributeError:
            return
    trace.append((proc, args, 0, True))


def _record_lisp_trace(exc, control_stack):
    """As an error passes out of a seval(), add that evaluator's calls in
    progress to exc.lisp_trace. Nested evaluators each add theirs on the way
    out, so the list ends up innermost-first."""
    trace = getattr(exc, "lisp_trace", None)
    if trace is None:
        try:
            trace = exc.lisp_trace = []
        except AttributeError:      # an exception type that won't take attributes
            return
    trace.extend(_stack_calls(control_stack))


def _trace_line(proc, args, tails, rejected=False):
    text = _call_text(proc, args)
    if rejected:
        text += "  [arguments rejected]"
    elif isinstance(proc, Macro):
        text += "  [macro transformer]"
    if tails:
        text += "  [+%d tail call%s]" % (tails, "" if tails == 1 else "s")
    return "  " + text


def format_call_stack(calls, title="Lisp traceback (most recent call last):"):
    """Format calls (innermost first) the way Python formats a traceback:
    outermost first, so the most recent call is next to the error message.
    A very long stack keeps its first and last frames. "" for no calls."""
    if not calls:
        return ""
    ordered = list(reversed(calls))
    if len(ordered) > TRACE_MAX_FRAMES:
        head, tail = ordered[:10], ordered[-(TRACE_MAX_FRAMES - 10):]
        hidden = len(ordered) - len(head) - len(tail)
        lines = [_trace_line(*c) for c in head]
        lines.append("  ... %d more calls ..." % hidden)
        lines.extend(_trace_line(*c) for c in tail)
    else:
        lines = [_trace_line(*c) for c in ordered]
    return title + "\n" + "\n".join(lines) + "\n"


def format_lisp_traceback(exc):
    """The chain of Lisp calls that led to `exc`, as text ("" if none)."""
    return format_call_stack(getattr(exc, "lisp_trace", None) or [])


def format_error_report(exc):
    """The report shown for an error by the REPL and batch mode:
    the chain of calls (if any), then `Error: message`."""
    return format_lisp_traceback(exc) + "Error: %s\n" % (exc,)


# ---------------------------------------------------------------------------
# Errors: naming the procedure that went wrong
# ---------------------------------------------------------------------------
#
# A builtin is a Python function. When it's given something it can't handle,
# Python raises its own exception, whose message doesn't say which builtin it
# was ("<lambda>() missing 1 required positional argument: 'b'"). The
# evaluator turns such an exception into a LispError that names the builtin
# and says what was wrong in Lisp terms ("cons: expected 2 arguments, got 1").
# The same goes for a Lisp procedure called with arguments that don't fit its
# parameters.

builtin_names = {}      # a builtin's Python function -> its Lisp name (make_global_env fills this in)


def define_builtin(env, name, function):
    """Bind `name` to the Python function `function` in env, and remember the
    name for error messages."""
    env[Symbol(name)] = function
    builtin_names[function] = name


def builtin_name(function):
    """The Lisp name of a builtin, for error messages."""
    name = builtin_names.get(function)
    if name is None:
        name = getattr(function, "__name__", "a built-in function")
    return str(name)


def call_builtin(function, args):
    """Call the builtin `function` with `args` (a Python list). A Python
    exception it raises becomes a LispError naming the builtin; a LispError
    passes through unchanged."""
    try:
        return _call_builtin_profiled(function, args) if _profiling else function(*args)
    except (LispError, RecursionError):
        raise
    except Exception as exc:
        raise builtin_error(function, args, exc) from exc


DIVIDING_BUILTINS = ("/", "mod", "quotient", "remainder")


def builtin_error(function, args, exc):
    """The LispError for the Python exception `exc`, which the builtin
    `function` raised when called with `args`."""
    name = builtin_name(function)
    if isinstance(exc, TypeError):
        expected = expected_argument_count(function, args)
        if expected is not None:
            return LispError("%s: expected %s, got %d" % (name, expected, len(args)))
    if isinstance(exc, (TypeError, AttributeError)):
        call = "(" + " ".join([name] + [_brief(a) for a in args]) + ")"
        return LispError("%s: an argument is the wrong type of value, in %s" % (name, call))
    if isinstance(exc, ZeroDivisionError) and name in DIVIDING_BUILTINS:
        return LispError("%s: division by zero" % name)     # (Python's words depend on its version and the kind of number)
    return LispError("%s: %s" % (name, exc))


def expected_argument_count(function, args):
    """If `args` is the wrong number of arguments for the Python function
    `function`, how many it takes: "2 arguments", "1 to 3 arguments", or
    "at least 1 argument". None if the count is right (or can't be known)."""
    try:
        signature = inspect.signature(function)
    except (TypeError, ValueError):
        return None
    try:
        signature.bind(*args)
        return None
    except TypeError:
        pass
    required = optional = 0
    any_number = False
    for parameter in signature.parameters.values():
        if parameter.kind == parameter.VAR_POSITIONAL:
            any_number = True
        elif parameter.kind in (parameter.POSITIONAL_ONLY, parameter.POSITIONAL_OR_KEYWORD):
            if parameter.default is parameter.empty:
                required += 1
            else:
                optional += 1
    if any_number:
        return "at least %s" % plural(required, "argument")
    if optional:
        return "%d to %s" % (required, plural(required + optional, "argument"))
    return plural(required, "argument")


def plural(n, word):
    """"1 argument", "2 arguments"."""
    return "%d %s%s" % (n, word, "" if n == 1 else "s")


def bind_arguments(proc, args, default_eval):
    """The new scope for a call of `proc` (a Procedure or Macro): its
    parameters bound to `args`. If they don't fit, a LispError that names
    proc -- and the call is added to the error's trace, since it never got a
    frame of its own. See Env.__init__ for default_eval."""
    try:
        return Env(proc.params, args, proc.env, rest_param=proc.rest_param,
                   keyword_specs=proc.keyword_specs, default_eval=default_eval,
                   optional_specs=proc.optional_specs)
    except LispError as exc:
        if getattr(proc, "is_scope", False):
            raise
        error = LispError("%s: %s" % (_proc_name(proc), exc))
        error.lisp_trace = getattr(exc, "lisp_trace", [])
        _record_rejected_call(error, proc, args)
        raise error from None


# ---------------------------------------------------------------------------
# Evaluator -- explicit-stack version
# ---------------------------------------------------------------------------
#
# seval() doesn't call itself to evaluate sub-expressions. It keeps an
# explicit "control stack" of work still to do and a "value stack" of
# results, and runs a loop, so how deeply Lisp code can recurse is limited
# by memory rather than by Python's recursion limit. Each control frame is
# a tuple starting with a tag:
#
#   ('EVAL', expr, env)             evaluate expr in env
#   ('APPLY', nargs)                apply a procedure to nargs arguments
#   ('SEQ', remaining_exprs, env)   discard a value, then run the rest of a body
#   ('IF', conseq, alt, env)        choose a branch once the test's value is in
#   ('DEFINE', name, env)           finish a (define name expr)
#   ('SET', name, env)              finish a (set! name expr)
#   ('COND_BRANCH', body, rest, env) act on a cond test's value
#   ('AND_CHECK', rest, env)        act on one `and` operand's value
#   ('OR_CHECK', rest, env)         act on one `or` operand's value
#   ('WITH_STRUCT', body, env)      bind a struct's slots as variables, then run body
#   ('RETURN_FROM', block)          leave the block, with the value that is in
#   ('CALL', proc, args, tails)     marks a user procedure's body, for traces; a
#                                   tail call replaces it (see "Call tracing")
#   ('MCALL', macro, exprs, 0)      the same for a macro's body; never replaced
#   ('BREAKPOINT', proc, args, env)  stop here if there's a breakpoint on proc, whose body is next
#
# These mark the body of a form that can be left before its end, by an error, a
# throw, or a return-from: see unwind(). Each has the state to go back to: how
# many values there were on the value stack, and the depth of the calls. When
# the body finishes normally, there is nothing to do for the first three.
#
#   ('BLOCK', block, n_values, depth)
#   ('CATCH', tag, n_values, depth)
#   ('CATCH_ERROR', kinds, var, handler_body, env, n_values, depth)
#   ('UNWIND_PROTECT', cleanup_body, env, depth)
#   ('GIVE', value)                 a cleanup is done: give the value of what it was for

SPECIAL_FORMS = {
    "quote", "if", "define", "set!", "lambda", "begin", "cond", "and", "or",
    "defmacro", "quasiquote", "breakpoint", "defstruct", "catch-error",
    "unwind-protect", "catch", "with-struct", "%scope-lambda", "backtrace", "defgeneric", "defmethod",
    "block", "return-from",
}


def error_kinds_named(spec):
    """The kinds of error that catch-error's :only names, a symbol or a list of them, as a set of strings."""
    names = pairs_to_list(spec) if isinstance(spec, Pair) else [spec]
    if not names or not all(isinstance(name, Symbol) and not isinstance(name, Keyword) for name in names):
        raise LispError("catch-error: :only is followed by a kind of error, such as network, or a list of them, not %s" % _brief(spec))
    return {str(name) for name in names}


def is_true(x):
    """Everything except #f counts as true (including '() and 0)."""
    return x is not False


def push_sequence(exprs, env, control_stack, value_stack):
    """Push frames to evaluate a body (a list of expressions) in order,
    keeping only the last value. Used for begin, procedure bodies, and the
    bodies of cond clauses."""
    if not exprs:
        value_stack.append(NIL)
    elif len(exprs) == 1:
        control_stack.append(('EVAL', exprs[0], env))
    else:
        control_stack.append(('SEQ', exprs[1:], env))
        control_stack.append(('EVAL', exprs[0], env))


def eval_cond(clauses, env, control_stack, value_stack):
    if not clauses:
        value_stack.append(NIL)
        return
    first, rest = clauses[0], clauses[1:]
    test = first.car
    body = pairs_to_list(first.cdr)
    if test == Symbol("else"):
        push_sequence(body, env, control_stack, value_stack)
    else:
        control_stack.append(('COND_BRANCH', body, rest, env))
        control_stack.append(('EVAL', test, env))


def eval_and(exprs, env, control_stack, value_stack):
    if not exprs:
        value_stack.append(True)
    elif len(exprs) == 1:
        control_stack.append(('EVAL', exprs[0], env))
    else:
        control_stack.append(('AND_CHECK', exprs[1:], env))
        control_stack.append(('EVAL', exprs[0], env))


def eval_or(exprs, env, control_stack, value_stack):
    if not exprs:
        value_stack.append(False)
    elif len(exprs) == 1:
        control_stack.append(('EVAL', exprs[0], env))
    else:
        control_stack.append(('OR_CHECK', exprs[1:], env))
        control_stack.append(('EVAL', exprs[0], env))


_gensym_counter = [0]


def gensym(base="g"):
    """A new symbol that can't collide with any name in the program: an
    UninternedSymbol, named %base-N (N counts up, so the names are easy to
    tell apart when printed). Lisp code gets it as (gensym), for macros that
    need temporary names."""
    _gensym_counter[0] += 1
    return UninternedSymbol("%%%s-%d" % (base, _gensym_counter[0]))


def eval_quasiquote(expr, env, depth=1):
    """The value of a quasiquoted template: (unquote x) is replaced by x's
    value, (unquote-splicing x) inside a list by the elements of x's value,
    and everything else is copied as-is. A nested quasiquote increases the
    depth, and unquote only evaluates at depth 1 -- the same as Scheme.

    This recursion is in Python, which is fine: its depth is how deeply the
    template is nested in the source code, never the size of any data."""
    if isinstance(expr, Pair):
        head = expr.car
        if head == Symbol("unquote") and isinstance(expr.cdr, Pair) and expr.cdr.cdr is NIL:
            if depth == 1:
                return seval(expr.cdr.car, env)
            return Pair(Symbol("unquote"),
                        Pair(eval_quasiquote(expr.cdr.car, env, depth - 1), NIL))
        if head == Symbol("quasiquote") and isinstance(expr.cdr, Pair) and expr.cdr.cdr is NIL:
            return Pair(Symbol("quasiquote"),
                        Pair(eval_quasiquote(expr.cdr.car, env, depth + 1), NIL))

        items = []
        rest = expr
        while isinstance(rest, Pair):
            item = rest.car
            is_splice = (isinstance(item, Pair) and item.car == Symbol("unquote-splicing")
                         and isinstance(item.cdr, Pair) and item.cdr.cdr is NIL)
            if is_splice and depth == 1:
                items.extend(pairs_to_list(seval(item.cdr.car, env)))
            elif is_splice:
                items.append(Pair(Symbol("unquote-splicing"),
                                   Pair(eval_quasiquote(item.cdr.car, env, depth - 1), NIL)))
            else:
                items.append(eval_quasiquote(item, env, depth))
            rest = rest.cdr
        tail = NIL if rest is NIL else eval_quasiquote(rest, env, depth)
        result = tail
        for item in reversed(items):
            result = Pair(item, result)
        return result

    if isinstance(expr, LispVector):
        # .tolist() gives plain Python numbers rather than numpy scalars, so the
        # rebuilt vector gets a compact dtype again.
        return LispVector([eval_quasiquote(x, env, depth) for x in expr.items.tolist()])

    return expr  # atoms (numbers, strings, symbols, booleans) are literal


def expand_macro(macro, arg_exprs):
    """Run a macro's body with the call's unevaluated argument expressions
    bound to its parameters, and return the expansion (the new code). The
    caller then evaluates the expansion in place of the macro call."""
    global _macros_expanding
    new_env = bind_arguments(macro, arg_exprs, raw_default)
    _macros_expanding += 1
    try:
        return eval_body(macro.body, new_env, call=(macro, arg_exprs))
    finally:
        _macros_expanding -= 1


# A macro call is expanded the first time it's evaluated, and the expansion is
# remembered for that call, so a macro used in a function that's called a
# million times is expanded once, not a million times. A big macro such as
# loop takes milliseconds to expand; without this it would dominate the run
# time. The cache is keyed on the call form itself (the same list of code,
# not an equal one), holds the macro that expanded it, and forgets an entry if
# that macro has been redefined. (verbose 3) logs an expansion when it's made.
_expansion_cache = {}       # id(call form) -> (the form, the macro, the expansion)
EXPANSION_CACHE_LIMIT = 20000       # code built and evaluated on the fly can't fill memory


def expand_macro_call(macro, form):
    """The expansion of `form`, a call of `macro`: expanded now if this exact
    form hasn't been expanded before (by this macro), otherwise remembered."""
    entry = _expansion_cache.get(id(form))
    if entry is not None and entry[0] is form and entry[1] is macro:
        return entry[2]
    expansion = expand_macro(macro, pairs_to_list(form.cdr))
    if _verbose_level >= VERBOSE_MACROS:
        _trace_macro_expansion(macro, form, expansion)
    if len(_expansion_cache) >= EXPANSION_CACHE_LIMIT:
        _expansion_cache.clear()
    _expansion_cache[id(form)] = (form, macro, expansion)      # holding form keeps its id from being reused
    return expansion


def struct_function_docs(type_name, slot_names):
    """What each function that (defstruct type_name slot...) makes does, as a dict of its name -> its docstring, which begins with how
    it is called. (help shows them, for a struct that is defined and for one in a library that is not loaded yet: see lisp_help.py.)"""
    made = "(made by defstruct)"
    docs = {
        "make-%s" % type_name: "(make-%s &key %s) -- a new %s, with each slot given by its keyword %s." % (
            type_name, " ".join(slot_names), type_name, made),
        "%s?" % type_name: "(%s? x) -- whether x is a %s, or of a type that includes it %s." % (type_name, type_name, made),
        "copy-%s" % type_name: "(copy-%s %s) -- a new %s with the same slots %s." % (type_name, type_name, type_name, made),
    }
    for slot in slot_names:
        docs["%s-%s" % (type_name, slot)] = "(%s-%s %s) -- the %s slot of a %s %s." % (type_name, slot, type_name, slot, type_name, made)
        docs["%s-%s-set!" % (type_name, slot)] = "(%s-%s-set! %s value) -- sets the %s slot of a %s %s." % (
            type_name, slot, type_name, slot, type_name, made)
    return docs


def define_struct(args, env):
    """(defstruct name slot...) or (defstruct (name option...) slot...); args is what follows the defstruct.
    The options are (:include parent [(slot default-expr)...]) and (:required-methods generic-function...): the
    generic functions that every instance, of this type or of one that includes it, must have a method of (making
    one is an error otherwise). Each slot is a symbol (default '()) or (slot default-expr). Defines, in env:
      make-<name>          a constructor taking one keyword argument per slot --
                           an ordinary &key Procedure whose body calls %make-struct
      <name>-<slot>        an accessor for each slot, inherited slots included
      <name>-<slot>-set!   a setter for each slot
      <name>?              a predicate
      copy-<name>          a shallow copy
    Each accepts an instance of this type or of any type that includes it. Returns the type's name."""
    name_form = args.car
    parent_type = None
    own_slots = []
    own_required_methods = []
    if isinstance(name_form, Pair):
        type_name = name_form.car
        opt_p = name_form.cdr
        while isinstance(opt_p, Pair):
            opt = opt_p.car
            if (isinstance(opt, Pair) and isinstance(opt.car, Keyword)
                    and opt.car == ":include" and isinstance(opt.cdr, Pair)):
                parent_name = opt.cdr.car
                parent_type = env.lookup_or_none(Symbol("%%struct-type-%s" % parent_name))
                if parent_type is None:
                    raise LispError(
                        "defstruct: :include parent %r is not a known struct type "
                        "(define it with defstruct first)" % (parent_name,))
                # (:include parent (slot new-default) ...) changes an inherited slot's
                # default, the same as redeclaring that slot in the main slot list.
                override_p = opt.cdr.cdr
                while isinstance(override_p, Pair):
                    override_spec = override_p.car
                    if not isinstance(override_spec, Pair):
                        raise LispError(
                            "defstruct: malformed :include slot override %r "
                            "(expected (slot-name default-expr))" % (override_spec,))
                    own_slots.append((override_spec.car, override_spec.cdr.car))
                    override_p = override_p.cdr
            elif isinstance(opt, Pair) and isinstance(opt.car, Keyword) and opt.car == ":required-methods":
                for method_name in pairs_to_list(opt.cdr):
                    if not isinstance(method_name, Symbol):
                        raise LispError("defstruct: :required-methods names generic functions, such as "
                                        "(:required-methods area), not %s" % to_string(method_name))
                    own_required_methods.append(method_name)
            else:
                raise LispError("defstruct: unsupported option in %r (the options are :include and :required-methods)"
                                 % (name_form,))
            opt_p = opt_p.cdr
    else:
        type_name = name_form

    p = args.cdr
    while isinstance(p, Pair):
        spec = p.car
        if isinstance(spec, Pair):
            own_slots.append((spec.car, spec.cdr.car))
        else:
            own_slots.append((spec, None))
        p = p.cdr
    seen = set()
    for slot_name, _ in own_slots:
        if slot_name in seen:
            raise LispError("defstruct: the slot %s of %s is given twice -- a slot is declared once (an inherited slot's "
                            "default is changed in :include or by naming it, not both)" % (slot_name, type_name))
        seen.add(slot_name)
    struct_type = LispStructType(type_name, own_slots, parent=parent_type, env=env, own_required_methods=own_required_methods)
    slots = struct_type.slots
    env[Symbol("%%struct-type-%s" % type_name)] = struct_type  # for a later defstruct's :include

    plist_items = []
    for slot_name, _ in slots:
        plist_items.append(list_to_pairs([Symbol("quote"), slot_name]))
        plist_items.append(slot_name)
    list_call = Pair(Symbol("list"), list_to_pairs(plist_items))
    make_body = list_to_pairs([Symbol("%make-struct"), struct_type, list_call])
    docs = struct_function_docs(type_name, [str(slot_name) for slot_name, _ in slots])
    env[Symbol("make-%s" % type_name)] = Procedure(
        [], [LispString(docs["make-%s" % type_name]), make_body], env, rest_param=None, keyword_specs=slots,
        name=Symbol("make-%s" % type_name), prints_by_name=True)

    def make_accessor(slot_name):
        def accessor(s):
            if not (isinstance(s, LispStruct) and s.struct_type.is_a(struct_type)):
                raise LispError("%s-%s: not a %s: %r" % (type_name, slot_name, type_name, s))
            return s.values[slot_name]
        accessor.struct_type = struct_type      # call-super needs to know whose slot this is
        accessor.slot_name = slot_name
        accessor.__doc__ = docs["%s-%s" % (type_name, slot_name)]
        return accessor

    def make_setter(slot_name):
        def setter(s, v):
            if not (isinstance(s, LispStruct) and s.struct_type.is_a(struct_type)):
                raise LispError("%s-%s-set!: not a %s: %r" % (type_name, slot_name, type_name, s))
            s.values[slot_name] = v
            return NIL
        setter.__doc__ = docs["%s-%s-set!" % (type_name, slot_name)]
        return setter

    for slot_name, _ in slots:
        define_builtin(env, "%s-%s" % (type_name, slot_name), make_accessor(slot_name))
        define_builtin(env, "%s-%s-set!" % (type_name, slot_name), make_setter(slot_name))

    def predicate(s, t=struct_type):
        return isinstance(s, LispStruct) and s.struct_type.is_a(t)
    predicate.__doc__ = docs["%s?" % type_name]
    define_builtin(env, "%s?" % type_name, predicate)

    def copier(s, t=struct_type):
        # A shallow copy, of the instance's own type -- so copying a child
        # instance through a parent's copy-<name> keeps its extra slots.
        if not (isinstance(s, LispStruct) and s.struct_type.is_a(t)):
            raise LispError("copy-%s: not a %s: %r" % (type_name, type_name, s))
        return LispStruct(s.struct_type, dict(s.values))
    copier.__doc__ = docs["copy-%s" % type_name]
    define_builtin(env, "copy-%s" % type_name, copier)

    return type_name


def define_generic(args, env):
    """(defgeneric name (parameter...) [documentation]) -- makes name a generic function, if it is not one yet (a function of that name
    that is not generic, such as a lazy-load's stand-in, is replaced; a generic function, with its methods, is kept). The
    parameters are for whoever reads it. Returns the name."""
    if not (isinstance(args, Pair) and isinstance(args.car, Symbol) and isinstance(args.cdr, Pair)):
        raise LispError("defgeneric: expected (defgeneric name (parameter...)), such as (defgeneric area (shape))")
    name = args.car
    check_name(name)
    if not isinstance(env.lookup_or_none(name), GenericFunction):
        env[name] = GenericFunction(name)
    generic = env[name]
    generic.parameters = args.cdr.car
    if isinstance(args.cdr.cdr, Pair):
        generic.documentation = str(args.cdr.cdr.car)
    return name


def define_method(args, env):
    """(defmethod name ((parameter type) parameter...) body...) -- adds a method to the generic function called name (making it,
    if there is no function of that name yet): the method that is called when the first argument is an instance of the struct
    type, or of a type that includes it and has no method of its own. A first parameter written without a type, or of type t,
    is the method for any other argument. Inside the body, (call-next-method) calls the method of the type this one extends. The
    other parameters are as lambda's. Returns the name."""
    if not (isinstance(args, Pair) and isinstance(args.car, Symbol) and isinstance(args.cdr, Pair)
            and isinstance(args.cdr.car, Pair)):
        raise LispError("defmethod: expected (defmethod name ((parameter type) parameter...) body...), "
                        "such as (defmethod area ((shape circle)) ...)")
    name, parameters, body = args.car, args.cdr.car, function_body(args.car, args.cdr.cdr)
    check_name(name)
    first = parameters.car
    if isinstance(first, Pair):
        variable, kind = first.car, (first.cdr.car if isinstance(first.cdr, Pair) else None)
        if kind is None or first.cdr.cdr is not NIL:
            raise LispError("defmethod: the first parameter is (name type), not %s" % to_string(first))
    else:
        variable, kind = first, Symbol("t")
    if kind == Symbol("t"):
        key = None
    elif isinstance(kind, Symbol) and env.lookup_or_none(Symbol("%%struct-type-%s" % kind)) is not None:
        key = str(kind)
    else:
        raise LispError("defmethod: %s is not a struct type (see defstruct), or t, so %s can have no method for it"
                        % (to_string(kind), name))
    fixed, optional, rest, keyword_specs = parse_params(Pair(variable, parameters.cdr))
    method = Procedure(fixed, body, env, rest_param=rest, keyword_specs=keyword_specs, name=name, optional_specs=optional)
    if _profiling:
        _coverage_defined(method, "%s (%s)" % (name, key if key is not None else "t"), env)
    generic = env.lookup_or_none(name)
    if generic is None:
        generic = env[name] = GenericFunction(name)
    elif not isinstance(generic, GenericFunction):
        raise LispError("defmethod: %s is already a function that is not generic; (defgeneric %s (...)) makes it one"
                        % (name, name))
    generic.methods[key] = method
    return name


def block_variable(name):
    """The variable that holds the Block of (block name ...) in the scope of its body."""
    return Symbol("%%block-%s" % name)


def block_to_leave(name, env):
    """The Block that a (return-from name ...) evaluated in env leaves; an error if it isn't written inside one of that name."""
    block = env.lookup_or_none(block_variable(name))
    if block is not None:
        return block
    if name == "nil":           # (what return leaves: see loop.lsp)
        raise LispError("return: not inside a loop -- return leaves a dolist, dotimes, do, while, or loop, and it must be "
                        "written inside the loop itself, not in a function that the loop calls. (return-from name value) "
                        "leaves the function called name")
    raise LispError("return-from: not inside anything called %s -- (return-from %s value) must be written inside the function, "
                    "the (block %s ...), or the (loop named %s ...) that it leaves"
                    % (to_string(name), to_string(name), to_string(name), to_string(name)))


def block_position(control_stack, block):
    """Where the block's BLOCK frame is on a control stack, or None if it isn't there."""
    for position in range(len(control_stack) - 1, -1, -1):
        frame = control_stack[position]
        if frame[0] == 'BLOCK' and frame[1] is block:
            return position
    return None


def catches_error(frame, exc):
    """Whether a control frame is that of a catch-error that catches the error exc: any error, or with :only, one of its
    kinds. No catch-error catches running out of Python's stack (RecursionError): a handler that did would carry on with a
    wrong value from somewhere in the middle of the calls, and nothing would say so."""
    if frame[0] != 'CATCH_ERROR' or not isinstance(exc, Exception) or isinstance(exc, RecursionError):
        return False
    kinds = frame[1]
    return kinds is None or getattr(exc, "kind", None) in kinds


def takes(frame, leaving):
    """Whether a control frame is that of the form that `leaving` goes to: the block of a return-from, the catch of a throw,
    or a catch-error that catches the error."""
    if isinstance(leaving, BlockReturn):
        return frame[0] == 'BLOCK' and frame[1] is leaving.block
    if isinstance(leaving, LispThrow):
        return frame[0] == 'CATCH' and catch_tags_match(leaving.tag, frame[1])
    return catches_error(frame, leaving)


def note_where_stopped(leaving, control_stack, env):
    """Before anything on the control stack is dropped: if `leaving` is an error that no catch-error on the stack catches, or
    an interrupt, keep the calls in progress, for the report; and for an error, let break-on-error stop the program here.
    Returns what the evaluation is being left for: `leaving`, unless something else came of that stop, such as an (abort)
    typed in the debug REPL."""
    if not isinstance(leaving, (Exception, KeyboardInterrupt)) or any(takes(frame, leaving) for frame in reversed(control_stack)):
        return leaving
    _record_lisp_trace(leaving, control_stack)
    if debug_state.break_on_error and isinstance(leaving, Exception):
        try:
            stop_on_error(leaving, env)
        except BaseException as instead:
            if isinstance(instead, Exception):          # (an error in the debug hook)
                _record_lisp_trace(instead, control_stack)
            return instead
    return leaving


def unwind(leaving, control_stack, value_stack, env):
    """Something stopped the evaluation that has these stacks: `leaving`, a Python exception that stands for an error, a
    throw, a return-from, an (abort), or an interrupt. Drop what was still to be done, the innermost first, running the
    cleanups of each unwind-protect on the way, as far as the form that `leaving` goes to, and make that form go on: a block
    or a catch with its value, a catch-error with its handler. If that form isn't on this control stack, everything is
    dropped, and `leaving` is raised again, for an evaluation further out (as when an error is in a function that map is
    calling). An error in a cleanup, or anything else that stops it, takes the place of `leaving`."""
    global _call_depth
    leaving = note_where_stopped(leaving, control_stack, env)
    while control_stack:
        frame = control_stack.pop()
        if frame[0] == 'PROFILE':
            _end_timing(frame[1], frame[2], frame[3])       # a timed call that is being left ends now (see "Profiling")
        elif frame[0] == 'UNWIND_PROTECT':
            _, cleanup_body, cleanup_env, _call_depth = frame
            try:
                eval_body(cleanup_body, cleanup_env)
            except BaseException as instead:
                leaving = note_where_stopped(instead, control_stack, env)
        elif takes(frame, leaving):
            n_values, _call_depth = frame[-2:]
            del value_stack[n_values:]
            if frame[0] == 'CATCH_ERROR':
                _, _, var_name, handler_body, handler_outer_env, _, _ = frame
                handler_env = Env(outer=handler_outer_env)
                handler_env[var_name] = LispString(str(leaving))
                push_sequence(handler_body, handler_env, control_stack, value_stack)
            else:
                value_stack.append(leaving.value)
            return
    raise leaving


def uses_return_from(name, forms):
    """Whether (return-from name ...) is anywhere in forms, a list of code."""
    to_look_at = list(forms)
    while to_look_at:
        form = to_look_at.pop()
        if isinstance(form, Pair):
            if form.car == "return-from" and isinstance(form.cdr, Pair) and form.cdr.car == name:
                return True
            to_look_at.append(form.car)
            to_look_at.append(form.cdr)
    return False


# A function inside another is defined each time that the outer one is called, so what function_body makes of its code is
# remembered, as a macro's expansion is (see _expansion_cache), and its code is looked through only once.
_function_body_cache = {}       # id(code) -> (the code, the body made of it)


def function_body(name, code):
    """The body of a function called name, as a list of forms, given its code as it is written (a Lisp list). If the code uses
    (return-from name value), which leaves the function, its forms go inside a (block name ...). Only then, because the last
    call in a block isn't a tail call. A documentation string stays first, outside the block."""
    entry = _function_body_cache.get(id(code))
    if entry is not None and entry[0] is code:
        return entry[1]
    body = pairs_to_list(code)
    if uses_return_from(name, body):
        n_documentation = 1 if len(body) > 1 and isinstance(body[0], LispString) else 0
        body = body[:n_documentation] + [Pair(Symbol("block"), Pair(name, list_to_pairs(body[n_documentation:])))]
    if len(_function_body_cache) >= EXPANSION_CACHE_LIMIT:
        _function_body_cache.clear()
    _function_body_cache[id(code)] = (code, body)               # holding the code keeps its id from being reused
    return body


def eval_special_form(op, args, env, control_stack, value_stack):
    """Handle one of the special forms in SPECIAL_FORMS by pushing whatever
    control frames are needed to carry out its evaluation."""
    if op == "quote":
        value_stack.append(args.car)

    elif op == "quasiquote":
        value_stack.append(eval_quasiquote(args.car, env))

    elif op == "breakpoint":
        # A special form so it sees the caller's actual environment (a paused
        # function's own variables) -- a function or macro can't. An optional
        # argument is evaluated there, to say where we stopped.
        message = seval(args.car, env) if args is not NIL else NIL
        stop_program("breakpoint", message, [], env)
        value_stack.append(NIL)

    elif op == "defmacro":
        # (defmacro name params body...) -- params as in lambda (see parse_params).
        name = args.car
        check_name(name)
        warn_if_builtin(name, env, op)
        fixed, optional, rest, keyword_specs = parse_params(args.cdr.car)
        body = function_body(name, args.cdr.cdr)
        env[name] = Macro(fixed, body, env, rest_param=rest, keyword_specs=keyword_specs, name=name,
                          optional_specs=optional)
        value_stack.append(name)

    elif op == "if":
        test, conseq = args.car, args.cdr.car
        alt_pair = args.cdr.cdr
        alt = alt_pair.car if isinstance(alt_pair, Pair) else NIL
        control_stack.append(('IF', conseq, alt, env))
        control_stack.append(('EVAL', test, env))

    elif op == "define":
        target = args.car
        if isinstance(target, Pair):
            # (define (name params...) body...) -- params as in lambda.
            name = target.car
            check_name(name)
            warn_if_builtin(name, env, op)
            fixed, optional, rest, keyword_specs = parse_params(target.cdr)
            body = function_body(name, args.cdr)
            env[name] = Procedure(fixed, body, env, rest_param=rest, keyword_specs=keyword_specs,
                                  name=name, optional_specs=optional)
            if _profiling:
                _coverage_defined(env[name], str(name), env)
            value_stack.append(name)
        else:
            name = target
            check_name(name)
            warn_if_builtin(name, env, op)
            control_stack.append(('DEFINE', name, env))
            control_stack.append(('EVAL', args.cdr.car, env))

    elif op == "set!":
        name = args.car
        check_name(name)
        try:
            scope = env.find(name)
        except LispError as error:
            raise LispError("%s -- set!, setf, and setq change a variable that exists already; (define %s ...) makes a new one"
                            % (error, name)) from None
        warn_if_builtin(name, scope, op)
        control_stack.append(('SET', name, env))
        control_stack.append(('EVAL', args.cdr.car, env))

    elif op == "lambda" or op == "%scope-lambda":
        # See parse_params() for the forms params can take. %scope-lambda is what
        # the let macro (macros_init.lsp) turns into: the same Procedure, marked
        # is_scope.
        fixed, optional, rest, keyword_specs = parse_params(args.car)
        body = pairs_to_list(args.cdr)
        value_stack.append(Procedure(fixed, body, env, rest_param=rest, keyword_specs=keyword_specs,
                                     is_scope=(op == "%scope-lambda"), optional_specs=optional))

    elif op == "begin":
        push_sequence(pairs_to_list(args), env, control_stack, value_stack)

    elif op == "cond":
        eval_cond(pairs_to_list(args), env, control_stack, value_stack)

    elif op == "and":
        eval_and(pairs_to_list(args), env, control_stack, value_stack)

    elif op == "or":
        eval_or(pairs_to_list(args), env, control_stack, value_stack)

    elif op == "defstruct":
        value_stack.append(define_struct(args, env))

    elif op == "defgeneric":
        value_stack.append(define_generic(args, env))

    elif op == "defmethod":
        value_stack.append(define_method(args, env))

    elif op == "backtrace":
        # (backtrace) prints the current chain of calls, as an error report would.
        # A special form so a user procedure named backtrace can't hide it.
        text = format_call_stack(_current_calls(), "Lisp call stack (most recent call last):")
        _trace_write(env, (text or "Lisp call stack: (empty -- not inside any procedure call)\n").rstrip("\n"))
        value_stack.append(NIL)

    elif op == "with-struct":
        # (with-struct struct-expr body...) binds each slot of the struct as a
        # variable, in a new scope, then runs body. A special form rather than a
        # macro because which names to bind depends on the struct's type, which
        # isn't known until struct-expr is evaluated; the WITH_STRUCT frame does
        # the binding once its value is ready.
        if not isinstance(args, Pair):
            raise LispError("with-struct: expected (with-struct struct-expr body...)")
        control_stack.append(('WITH_STRUCT', pairs_to_list(args.cdr), env))
        control_stack.append(('EVAL', args.car, env))

    elif op == "catch-error":
        # (catch-error protected-expr (var) [:only kinds] handler-body...): if
        # evaluating protected-expr raises an error -- a LispError or a Python
        # exception from a builtin, such as sqrt's ValueError -- bind var to the
        # message and return handler-body's value instead. With :only, only an error
        # of one of the kinds (see LispError) is caught, and any other passes on as
        # if this weren't here. (KeyboardInterrupt and the like still propagate, and
        # so does running out of Python's stack: see catches_error.) As for block, a
        # frame under protected-expr marks the place to go back to: see unwind().
        protected_expr = args.car
        var_name = args.cdr.car.car
        handler_body = pairs_to_list(args.cdr.cdr)
        kinds = None                            # (every error)
        if handler_body and isinstance(handler_body[0], Keyword) and str(handler_body[0]) == ":only":
            if len(handler_body) < 2:
                raise LispError("catch-error: :only is followed by the kinds of error to catch, such as (network)")
            kinds = error_kinds_named(handler_body[1])
            handler_body = handler_body[2:]
        control_stack.append(('CATCH_ERROR', kinds, var_name, handler_body, env, len(value_stack), _call_depth))
        control_stack.append(('EVAL', protected_expr, env))

    elif op == "unwind-protect":
        # (unwind-protect protected-expr cleanup-expr...): evaluate protected-expr
        # and return its value, but run the cleanup expressions afterwards however
        # protected-expr finishes -- normally, with an error, or by a throw. Its
        # UNWIND_PROTECT frame runs them: the evaluator, if it reaches the frame
        # because protected-expr finished, and unwind() if something else stopped it.
        if not isinstance(args, Pair):
            raise LispError("unwind-protect: expected (unwind-protect protected-expr cleanup-expr...)")
        control_stack.append(('UNWIND_PROTECT', pairs_to_list(args.cdr), env, _call_depth))
        control_stack.append(('EVAL', args.car, env))

    elif op == "catch":
        # (catch tag body...): evaluate tag, then body. If (throw tag value) runs
        # during body -- directly, or in any function body calls -- stop right
        # there and return value; otherwise return body's value. The innermost
        # catch with a matching tag (see catch_tags_match) gets the throw: its CATCH
        # frame, under the body, marks the place to go back to (see unwind()).
        if not isinstance(args, Pair):
            raise LispError("catch: expected (catch tag body...)")
        tag = seval(args.car, env)
        control_stack.append(('CATCH', tag, len(value_stack), _call_depth))
        push_sequence(pairs_to_list(args.cdr), env, control_stack, value_stack)

    elif op == "block":
        # (block name body...): evaluate the body, and return the value of its last form; or, if a (return-from name value)
        # written in the body runs, stop right there and return value. The BLOCK frame under the body marks the place to go
        # back to (see unwind()), so blocks can be inside each other as deeply as calls can.
        # Loops make a block called nil, which is what return leaves; for a function's, see function_body.
        name = args.car
        if not isinstance(name, Symbol) or isinstance(name, Keyword):
            raise LispError("block: expected (block name body...), and the name must be a symbol, not %s" % to_string(name))
        block = Block(name)
        body_env = Env(outer=env)
        body_env[block_variable(name)] = block
        control_stack.append(('BLOCK', block, len(value_stack), _call_depth))
        push_sequence(pairs_to_list(args.cdr), body_env, control_stack, value_stack)

    elif op == "return-from":
        # (return-from name [value]) -- see block
        name, value_forms = args.car, pairs_to_list(args.cdr)
        if len(value_forms) > 1:
            raise LispError("return-from: expected (return-from name [value]), with one value, not %d" % len(value_forms))
        control_stack.append(('RETURN_FROM', block_to_leave(name, env)))
        push_sequence(value_forms, env, control_stack, value_stack)

    else:
        raise LispError("unknown special form: %s" % op)


def seval(expr, env, call=None, stacks=None):
    """Evaluate a Lisp expression in an environment -- with an explicit stack
    rather than Python recursion (see the comment above SPECIAL_FORMS).

    call (optional): (procedure_or_macro, args) when this evaluation is
    running a procedure or macro body -- apply_proc() and expand_macro() pass
    it so that call gets a frame of its own and shows up in traces.

    stacks (optional): the control stack and the value stack to use, for a
    generator, which keeps its own from one value to the next. expr is then
    evaluated on top of the work that is still to be done on them. (See
    "Generators", below.)

    If an error escapes, the calls in progress are recorded on the exception
    (exc.lisp_trace) on its way out."""
    global _call_depth
    if type(expr) is FormWithLiterals:
        expr = resolve_literals(expr, env)      # (its #S(...), #H(...) and #. are made now, after the forms before it ran)
    control_stack, value_stack = stacks if stacks is not None else ([], [])
    control_stack.append(('EVAL', expr, env))
    entry_depth = _call_depth
    if call is not None:
        proc, args = call
        if isinstance(proc, Macro):
            control_stack.insert(0, ('MCALL', proc, args, 0))
        else:
            control_stack.insert(0, ('CALL', proc, args, 0))
            if debug_state.breakpoints:
                control_stack.append(('BREAKPOINT', proc, args, env))
            if _verbose_level:
                _trace_enter(proc, args, False)
            if _profiling:
                frame = _profile_enter(proc)
                if frame is not None:
                    control_stack.insert(0, frame)
    if not _active_stacks and sys.getrecursionlimit() < PYTHON_RECURSION_LIMIT:
        sys.setrecursionlimit(PYTHON_RECURSION_LIMIT)
    _active_stacks.append(control_stack)
    try:
        while True:
            try:
                return _run_eval_loop(control_stack, value_stack)
            except BaseException as leaving:
                unwind(leaving, control_stack, value_stack, env)
                # (it raises, unless something on the control stack takes it: then go around again, and carry on from there)
    except RecursionError as exc:
        _call_depth = entry_depth
        if len(_active_stacks) == 1:
            # The outermost evaluation: every nested one has finished, so there is room on the stack again.
            raise nested_too_deeply(exc) from None
        raise
    except BaseException:
        _call_depth = entry_depth
        raise
    finally:
        _active_stacks.pop()


def nested_too_deeply(exc):
    """The Lisp error for a program that ran out of Python's stack (exc, a
    RecursionError), with the calls that were in progress, for the report."""
    error = LispError("the program is nested too deeply: map, filter, apply, eval, load, and a generator that is asked "
                      "for a value each start an evaluation inside the one that is running, and there can be only a few "
                      "thousand of those, each inside another. (An ordinary call of a function by itself can go as "
                      "deep as memory allows.) Is a function calling itself without end?")
    error.lisp_trace = getattr(exc, "lisp_trace", None)
    return error


def _run_eval_loop(control_stack, value_stack):
    """The evaluator proper -- see seval(), its only caller. Returns the value of the expression when nothing is left on the
    control stack; or, in a generator, the value of a yield, with the rest of the generator's body left there."""
    while control_stack:
        frame = control_stack.pop()
        tag = frame[0]

        if tag == 'EVAL':
            _, x, cur_env = frame
            if isinstance(x, Keyword):
                value_stack.append(x)          # self-evaluating, like #t/numbers
            elif isinstance(x, Symbol):
                value_stack.append(cur_env.find(x)[x])
            elif not isinstance(x, Pair):
                if type(x) in LITERAL_TYPES:    # a #S(...), #H(...) or #. in code that parse did not read (a program built it, say)
                    x = resolve_literals(x, cur_env)
                value_stack.append(x)          # self-evaluating literal
            else:
                op, args = x.car, x.cdr
                if isinstance(op, Symbol) and op in SPECIAL_FORMS:
                    try:
                        eval_special_form(op, args, cur_env, control_stack, value_stack)
                    except (AttributeError, TypeError) as exc:
                        # e.g. (define x), where the code expected more parts
                        raise LispError("%s: badly formed: %s" % (op, _brief(x))) from exc
                    continue
                # A macro gets its arguments unevaluated, so check for one before
                # evaluating anything. Its expansion is pushed as an ordinary EVAL frame,
                # so a macro call in tail position is still a proper tail call.
                macro = cur_env.lookup_or_none(op) if isinstance(op, Symbol) else None
                if isinstance(macro, Macro):
                    expansion = expand_macro_call(macro, x)
                    control_stack.append(('EVAL', expansion, cur_env))
                else:
                    # A procedure call: push APPLY first (so it runs last), then the
                    # arguments in reverse, then the operator (so it's evaluated first).
                    arg_list = pairs_to_list(args)
                    control_stack.append(('APPLY', len(arg_list)))
                    for a in reversed(arg_list):
                        control_stack.append(('EVAL', a, cur_env))
                    control_stack.append(('EVAL', op, cur_env))

        elif tag == 'APPLY':
            _, nargs = frame
            collected = [value_stack.pop() for _ in range(nargs + 1)]
            collected.reverse()
            proc, arg_values = collected[0], collected[1:]
            new_env = None
            if isinstance(proc, GenericFunction):           # the method for the first argument's type is called, as a procedure is
                proc, new_env = bind_method(proc.applicable(arg_values), arg_values)
            if isinstance(proc, Procedure):
                if new_env is None:
                    new_env = bind_arguments(proc, arg_values, eval_default)
                if not proc.is_scope:
                    # Leave a CALL frame under the body, naming this call for traces. If
                    # the top of the stack is already a CALL frame, nothing is waiting for
                    # the caller's value: this is a TAIL call, so it replaces that frame
                    # (keeping tail calls constant-space) and counts the call it absorbed.
                    tails = 0
                    if control_stack and control_stack[-1][0] == 'CALL':
                        tails = control_stack.pop()[3] + 1
                        if _verbose_level:
                            _trace_enter(proc, arg_values, True)
                    elif _verbose_level:
                        _trace_enter(proc, arg_values, False)
                    if _profiling:
                        frame = _profile_enter(proc, control_stack[-1] if control_stack else None)
                        if frame is not None:
                            control_stack.append(frame)
                    control_stack.append(('CALL', proc, arg_values, tails))
                    check_breakpoint(proc, arg_values, new_env)     # see "Debugging", below
                push_sequence(proc.body, new_env, control_stack, value_stack)
            elif callable(proc):
                # call_builtin(proc, arg_values), written out here because this
                # is the evaluator's busiest line
                try:
                    value_stack.append(_call_builtin_profiled(proc, arg_values) if _profiling else proc(*arg_values))
                except (LispError, RecursionError):
                    raise
                except Exception as exc:
                    raise builtin_error(proc, arg_values, exc) from exc
            elif isinstance(proc, GeneratorYield):
                # (yield value): stop here, with the rest of the generator's body still on the stacks (see "Generators")
                return proc.value_to_give(arg_values, control_stack)
            else:
                raise LispError("not a procedure: %s -- the first thing in a call must be a procedure"
                                % (_brief(proc),))

        elif tag == 'CALL':
            # A procedure's body finished normally; its value is on the value stack.
            if _verbose_level:
                _trace_leave(frame[1], frame[2], frame[3], value_stack[-1])

        elif tag == 'MCALL':
            pass    # a macro transformer finished; nothing to log or unwind

        elif tag == 'BLOCK' or tag == 'CATCH' or tag == 'CATCH_ERROR':
            pass    # the body finished, and nothing had to be caught; its value is on the value stack

        elif tag == 'UNWIND_PROTECT':
            _, cleanup_body, cleanup_env, _ = frame     # the body finished: now the cleanup, and then the body's value
            control_stack.append(('GIVE', value_stack.pop()))
            push_sequence(cleanup_body, cleanup_env, control_stack, value_stack)

        elif tag == 'GIVE':
            value_stack[-1] = frame[1]

        elif tag == 'RETURN_FROM':
            block = frame[1]
            if not any(block_position(stack, block) is not None for stack in reversed(_active_stacks)):
                raise LispError("return-from: the block %s has already finished, so it can't be left again -- the function "
                                "with the return-from was called after the block that it was made in returned"
                                % to_string(block.name))
            raise BlockReturn(block, value_stack.pop())

        elif tag == 'PROFILE':
            _end_timing(frame[1], frame[2], frame[3])       # a timed call finished (see "Profiling")

        elif tag == 'BREAKPOINT':
            check_breakpoint(frame[1], frame[2], frame[3])  # see "Debugging", below

        elif tag == 'SEQ':
            _, remaining, seq_env = frame
            value_stack.pop()  # discard the value of the expr just run
            push_sequence(remaining, seq_env, control_stack, value_stack)

        elif tag == 'IF':
            _, conseq, alt, if_env = frame
            branch = conseq if is_true(value_stack.pop()) else alt
            control_stack.append(('EVAL', branch, if_env))

        elif tag == 'DEFINE':
            _, name, def_env = frame
            value = value_stack.pop()
            if isinstance(value, Procedure) and value.name is None and not value.is_scope:
                value.name = name       # (define f (lambda ...)) -- f labels it in traces
            def_env[name] = value
            value_stack.append(name)

        elif tag == 'SET':
            _, name, set_env = frame
            set_env.find(name)[name] = value_stack.pop()
            value_stack.append(NIL)

        elif tag == 'COND_BRANCH':
            _, body, rest, cond_env = frame
            if is_true(value_stack.pop()):
                push_sequence(body, cond_env, control_stack, value_stack)
            else:
                eval_cond(rest, cond_env, control_stack, value_stack)

        elif tag == 'AND_CHECK':
            _, rest, and_env = frame
            val = value_stack.pop()
            if not is_true(val):
                value_stack.append(False)
            else:
                eval_and(rest, and_env, control_stack, value_stack)

        elif tag == 'OR_CHECK':
            _, rest, or_env = frame
            val = value_stack.pop()
            if is_true(val):
                value_stack.append(val)
            else:
                eval_or(rest, or_env, control_stack, value_stack)

        elif tag == 'WITH_STRUCT':
            _, body, outer_env = frame
            s = value_stack.pop()
            if not isinstance(s, LispStruct):
                raise LispError("with-struct: not a struct: %r" % (s,))
            # The instance's own type decides which names are bound, so a child
            # instance gets its extra slots too.
            struct_env = Env(outer=outer_env)
            for slot_name, _default in s.struct_type.slots:
                struct_env[slot_name] = s.values[slot_name]
            # Same tail-call treatment as let's body: the last expression
            # is pushed as a plain EVAL frame, nothing left to resume.
            push_sequence(body, struct_env, control_stack, value_stack)

        else:
            raise LispError("unknown control frame: %r" % (tag,))

    return value_stack.pop()


def bind_method(methods, args):
    """The first of the applicable methods, and the scope of a call of it with these arguments: its parameters bound, and also
    call-next-method (which calls the next of the methods, with the same arguments, or with others if it is given some) and
    next-method-p (whether there is a next method)."""
    method, rest = methods[0], methods[1:]
    new_env = bind_arguments(method, args, eval_default)

    def call_next_method(*new_args):
        if not rest:
            raise LispError("call-next-method: there is no next method for %s" % (method.name,))
        return apply_method(rest, list(new_args) if new_args else args)

    new_env[Symbol("call-next-method")] = call_next_method
    new_env[Symbol("next-method-p")] = lambda: bool(rest)
    return method, new_env


def apply_method(methods, args):
    """Calls the first of the applicable methods with these arguments (used where the evaluator itself is not calling it)."""
    method, new_env = bind_method(methods, args)
    return eval_body(method.body, new_env, call=(method, args))


def eval_body(body, env, call=None):
    """Evaluate a list of expressions in env and return the last value."""
    return seval(Pair(Symbol("begin"), list_to_pairs(body)), env, call)


def apply_proc(proc, args):
    """Call a procedure -- a Lisp Procedure or a Python builtin -- with a
    list of already-evaluated arguments. Used by builtins that take a
    procedure argument (map, filter, sort, apply, ...)."""
    if isinstance(proc, Procedure):
        new_env = bind_arguments(proc, args, eval_default)
        return eval_body(proc.body, new_env, call=(proc, args))
    if callable(proc):
        return call_builtin(proc, args)
    if isinstance(proc, GeneratorYield):
        return proc.value_to_give(args, None)       # (an error: a builtin is calling it)
    raise LispError("not a procedure: %s" % (_brief(proc),))


# ---------------------------------------------------------------------------
# Generators
# ---------------------------------------------------------------------------
#
# A generator's body is evaluated a part at a time: each time that a value is
# asked for, it runs as far as its next (yield value). That is simple here,
# because the work that an evaluation still has to do is not in Python's own
# stack, but in the control stack and the value stack, which are two lists. So
# a generator has two of its own. (yield value) makes _run_eval_loop() return
# the value, with the rest of the body still on them, and the generator goes on
# when seval() is called with them again.
#
# So nothing runs between one value and the next (there is no thread), and a
# generator that is never asked again is only some lists, which Python throws
# away like any other value.
#
# LIMIT: the yield must be evaluated on the generator's own stacks. It is in
# any special form or macro, and in a function that the body defines and calls.
# It isn't in a function that a builtin such as map calls: that is another
# evaluation, with stacks of its own, inside a Python function that can't be
# stopped in the middle. (Nor in a comma of a backquote, for the same reason.)
# GeneratorYield makes it an error that says so.
#
# The Lisp-callable functions are in lisp_generators.py, and the macros,
# define-generator, generator, and yield-from, in macros_init.lsp.

# What a generator can be doing, as it is printed:
NOT_STARTED, PAUSED, RUNNING, FINISHED, CLOSED, FAILED = (
    "not started", "paused", "running", "finished", "closed", "stopped by an error")


class GeneratorClosed(BaseException):
    """What a generator's body is left for when the generator is closed: see Generator.close and unwind."""


class GeneratorYield:
    """The value of the variable yield in a generator's body: what (yield value) calls."""

    def __init__(self, generator):
        self.generator = generator

    def value_to_give(self, args, control_stack):
        """The value of a (yield value) with these arguments, if the evaluator that has this control stack (None for a
        builtin) is the generator's own, so that the generator can be paused; otherwise an error."""
        if len(args) != 1:
            hint = " (the yield of a bond is bond-yield)" if len(args) > 1 else ""
            raise LispError("yield: expected 1 argument, the value to give, got %d%s" % (len(args), hint))
        if self.generator.state != RUNNING:
            raise LispError("yield: %s isn't running now, so it can't give a value -- the function with the yield was kept, "
                            "and called from outside the generator" % self.generator.description())
        if control_stack is not self.generator.control_stack:
            raise LispError("yield: %s can't pause here, where something else is waiting for a value: a builtin that is calling "
                            "this function (map, for-each, sort, apply, ...), another generator, or a comma in a backquote. Use a "
                            "loop (dolist, loop, while, ...), or call the function yourself" % self.generator.description())
        return args[0]

    def __repr__(self):
        return "#<yield of %s>" % self.generator.description()


class Generator:
    """A generator, made by (generator body...) or by calling a function that define-generator made. `body` is a procedure
    whose one parameter is yield."""

    def __init__(self, name, body):
        self.name = name                # a string, or None
        self.body = body
        self.state = NOT_STARTED
        self.control_stack = []         # what is still to be done in the body,
        self.value_stack = []           # and the values that it is waiting to use
        self.calls_in_progress = 0      # how many traced calls it is paused inside (see _call_depth)
        self.found = []                 # the next value, if the body has given it and nobody has taken it yet
        self.n_taken = 0                # how many values have been taken
        self.error_message = None       # if it was stopped by an error, what the error said
        body.name = Symbol("generator %s" % name if name else "generator")      # (for a report of an error)

    def has_next(self):
        """Whether there is another value. The body has to run as far as its next yield to know; the value is kept."""
        if not self.found:
            self.run()
        return bool(self.found)

    def take_next(self):
        """The next value, which has_next has just said that there is."""
        self.n_taken += 1
        return self.found.pop()

    def __iter__(self):
        while self.has_next():
            yield self.take_next()

    def run(self):
        """Run the body as far as its next yield, and keep the value that it gives in found; or as far as its end."""
        global _call_depth
        if self.state == RUNNING:
            raise LispError("%s is asking itself for its next value, which it is still working out" % self.description())
        if self.state == FAILED:
            raise LispError("%s was stopped by an error, so it can't give any more values. The error was: %s"
                            % (self.description(), self.error_message))
        if self.state in (FINISHED, CLOSED):
            return
        starting = self.state == NOT_STARTED
        stacks = (self.control_stack, self.value_stack)
        depth_before, n_timed_before = _call_depth, len(profile_state.active)
        self.state = RUNNING
        try:
            if starting:
                scope = bind_arguments(self.body, [GeneratorYield(self)], eval_default)
                value = seval(Pair(Symbol("begin"), list_to_pairs(self.body.body)), scope, call=(self.body, []), stacks=stacks)
            else:
                _call_depth += self.calls_in_progress
                value = seval(NIL, self.body.env, stacks=stacks)        # go on: '() is the value of the yield it paused at
        except (LispThrow, BlockReturn):        # the body was left, for a catch or a block outside the generator
            self.state = CLOSED
            raise
        except BaseException as stopped:
            self.state = FAILED
            self.error_message = str(stopped) or "it was interrupted"
            raise
        finally:
            self.calls_in_progress = _call_depth - depth_before
            _call_depth = depth_before
            del profile_state.active[n_timed_before:]
        if self.control_stack:          # (the frame of the body's own call, at least, is there until the end)
            self.state = PAUSED
            self.found.append(value)
        else:
            self.state = FINISHED

    def close(self):
        """Give no more values, and run the cleanups of the unwind-protects that the body is paused inside."""
        global _call_depth
        if self.state == RUNNING:
            raise LispError("generator-close!: %s is running, so it can't be closed" % self.description())
        if self.state in (NOT_STARTED, PAUSED):
            self.state = CLOSED
        self.found.clear()
        depth_before = _call_depth
        try:
            unwind(GeneratorClosed(), self.control_stack, self.value_stack, self.body.env)
        except GeneratorClosed:
            pass            # (nothing in the body takes it, so unwind always raises it again at the end)
        finally:
            _call_depth = depth_before

    def description(self):
        """"the generator count-up", for an error message."""
        return "the generator %s" % self.name if self.name else "the generator"

    def __repr__(self):
        what = "generator %s" % self.name if self.name else "generator"
        after = "" if self.state in (NOT_STARTED, RUNNING) else " after %s" % plural(self.n_taken, "value")
        return "#<%s, %s%s>" % (what, self.state, after)


# ---------------------------------------------------------------------------
# Helpers for checking and converting builtin arguments
# ---------------------------------------------------------------------------

def check_numbers(args, name):
    for a in args:
        if not isinstance(a, (int, float)) or isinstance(a, bool):
            raise LispError("%s: not a number: %r" % (name, a))


def check_vector_elements(args, name):
    """Vectors hold numbers, strings, and dates -- not booleans or lists."""
    for a in args:
        if isinstance(a, bool) or not isinstance(a, (int, float, LispString, LispDate)):
            raise LispError("%s: not a number, string, or date: %r" % (name, a))


def keyword_options(options, allowed, who):
    """A builtin's trailing :name value arguments, as a dict (name -> value)."""
    if len(options) % 2:
        raise LispError("%s: after the first arguments come :name value pairs, such as :weight \"balance\"" % who)
    result = {}
    for name, value in zip(options[::2], options[1::2]):
        key = str(name)[1:] if isinstance(name, Keyword) else None
        if key not in allowed:
            raise LispError("%s: %s isn't an option -- the options are %s"
                            % (who, _brief(name), ", ".join(":" + a for a in allowed)))
        result[key] = value
    return result


def numeric_value(v):
    """A vector element as a plain number: a date becomes its day number
    (date.toordinal()); a number is returned unchanged."""
    if isinstance(v, LispDate):
        return v.date.toordinal()
    return v

# ---------------------------------------------------------------------------
# Printer
# ---------------------------------------------------------------------------

def to_display_string(x):
    """Render a value the way `display` would (strings without quotes)."""
    if x is True:
        return "#t"
    if x is False:
        return "#f"
    if x is NIL:
        return "()"
    if isinstance(x, LispString):
        return x
    if isinstance(x, (Pair, LispVector, LispDate, LispStruct, LispHashTable, Procedure, GenericFunction)) or inspect.isroutine(x):
        return to_string(x)
    return str(x)


TOP_LEVEL_MAX_ITEMS = 100      # the most elements of a list, vector or hash table shown as the value of a notebook cell or a console line


def more_items_note(count):
    """What stands for the elements of a list, vector or hash table that aren't shown."""
    return "... (%s more)" % format(count, ",")


def to_string(x, max_items=None, readably=False):
    """A value as the REPL prints it (strings in quotes), which read-from-string reads back as the same value: a struct
    as #S(type :slot value ...), a hash table as #H((key . value) ...), and a function as #. and its code,
    #.(lambda (x) ...), or for a builtin, a generic function or a struct's constructor, #. and its name, #.car. With
    max_items, a list, vector or hash table (at any depth) shows only its first max_items elements, and how many more it
    has: a notebook cell's value is shown that way, so that a vector of a million numbers doesn't fill the page. A value
    that holds itself (a hash table that is one of its own values, say) is an error, since printing it would never end.

    With readably, as Common Lisp's *print-readably*, what would not read back as it is is an error, rather than
    printed: a value that is not data, which prints as #<...>, and a closure, a function that uses variables of the
    place where it was made, whose values its code doesn't have (see closure_variables)."""
    return _written(x, max_items, set(), readably)


def _holds_itself(x):
    """The error for printing x, which holds itself."""
    what = {Pair: "list", LispVector: "vector", LispHashTable: "hash table", Procedure: "function"}.get(type(x))
    if isinstance(x, LispStruct):
        what = "%s (a struct)" % (x.struct_type.name,)
    return LispError("this %s holds itself (it is one of its own elements or values, or is inside one of them), so it "
                     "can't be printed: the printing would never end" % (what or "value",))


def _goes_round(x):
    """The error for printing x, a list whose cdrs come back to it."""
    return LispError("this list goes round in a circle (the cdr of one of its pairs is an earlier pair of it, as set-cdr! "
                     "can make it), so it can't be printed: the printing would never end")


_SHORT_CODE = 60        # the characters of a function's code that an error message shows


def _not_readable(x):
    """The error for printing x readably, which can't be: x is a closure, a builtin without a name, or not data."""
    if isinstance(x, Procedure):
        code = to_string(reconstruct_procedure_source(x))
        uses = closure_variables(x)
        return LispError("the function #.%s uses %s, %s of the place where it was made, and its code doesn't have %s: "
                         "read back, it would look %s up at the top level instead"
                         % (code if len(code) <= _SHORT_CODE else code[:_SHORT_CODE - 3] + "...", ", ".join(uses),
                            "a variable" if len(uses) == 1 else "variables", "its value" if len(uses) == 1 else "their values",
                            "it" if len(uses) == 1 else "them"))
    if inspect.isroutine(x):
        return LispError("%s is a function written in Python that has no name, so it can't be written so that it reads back"
                         % (_brief(x),))
    return LispError("%s is not data, so it can't be written so that it reads back: it says what it is, and not how to "
                     "make it again" % (_brief(x),))


def _written(x, max_items, inside, readably):
    """to_string's work. inside is the ids of the lists, vectors, structs, hash tables and functions that x is in, that
    are being printed, so that one that is inside itself is found."""
    if x is True:
        return "#t"
    if x is False:
        return "#f"
    if x is NIL:
        return "()"
    if isinstance(x, LispString):
        # A backslash or quote mark inside the string is written with a backslash
        # before it, as you'd type it, so the printed form reads back as the same
        # string. Newlines and tabs are left as they are, so long text stays readable.
        return '"%s"' % x.replace("\\", "\\\\").replace('"', '\\"')
    if isinstance(x, LispDate):
        return x.date.isoformat()
    if isinstance(x, GenericFunction):
        return "#." + str(x.name)
    if inspect.isroutine(x):            # a builtin: a function written in Python, which has no code to show, but a name
        name = builtin_names.get(x)
        if name:
            return "#." + name
        if readably:
            raise _not_readable(x)
        return "#<builtin>"
    if not isinstance(x, (Pair, LispVector, LispStruct, LispHashTable, Procedure)):
        if readably and not isinstance(x, (int, float, np.generic, Symbol)):
            raise _not_readable(x)
        return str(x)
    if id(x) in inside:
        raise _holds_itself(x)
    inside.add(id(x))
    if isinstance(x, LispVector):
        # Not .tolist(): str() of a float32 prints the short value it actually
        # holds (0.964), while a Python float would print 0.9639999866485596.
        shown = x.items if max_items is None else x.items[:max_items]
        parts = [_written(item, max_items, inside, readably) for item in shown]
        if len(shown) < len(x.items):
            parts.append(more_items_note(len(x.items) - len(shown)))
        text = "#(" + " ".join(parts) + ")"
    elif isinstance(x, LispStruct):
        parts = ["%s %s" % (Keyword(":" + slot_name), _written(x.values.get(slot_name), max_items, inside, readably))
                 for slot_name, _ in x.struct_type.slots]
        text = "#S(%s %s)" % (x.struct_type.name, " ".join(parts)) if parts else "#S(%s)" % (x.struct_type.name,)
    elif isinstance(x, LispHashTable):
        entries = list(x.table.items())
        shown = entries if max_items is None else entries[:max_items]
        parts = [_written(Pair(key, value), max_items, inside, readably) for key, value in shown]   # as hash-table->alist prints
        if len(shown) < len(entries):
            parts.append(more_items_note(len(entries) - len(shown)))
        text = "#H(" + " ".join(parts) + ")"
    elif isinstance(x, Procedure):
        if x.prints_by_name and x.name is not None:
            text = "#." + str(x.name)
        else:
            if readably and closure_variables(x):
                raise _not_readable(x)
            text = "#." + _written(reconstruct_procedure_source(x), max_items, inside, readably)
    else:
        text = _written_list(x, max_items, inside, readably)
    inside.discard(id(x))
    return text


def _written_list(x, max_items, inside, readably):
    """A list, as to_string prints it. A list whose cdrs come back to one of its pairs (set-cdr! can make one) is an
    error: it is found by a second place in the list, which moves along it at half the speed of the one being printed,
    and which the one being printed comes to again only if the list goes round in a circle."""
    parts = []
    count = 0                           # the elements gone past, printed or not
    p = slower = x
    while isinstance(p, Pair):
        if max_items is None or count < max_items:
            parts.append(_written(p.car, max_items, inside, readably))
        count += 1
        p = p.cdr
        if count % 2 == 0:
            slower = slower.cdr
        if p is slower:
            raise _goes_round(x)
    if count > len(parts):
        return "(" + " ".join(parts + [more_items_note(count - len(parts))]) + ")"
    if p is NIL:
        return "(" + " ".join(parts) + ")"
    return "(" + " ".join(parts) + " . " + _written(p, max_items, inside, readably) + ")"


PRETTY_PRINT_ONE_LINE_LIMIT = 8     # a list or vector of this many atoms or fewer is printed on one line


def pretty_print_string(expr):
    """A value or expression as a deliberately spread-out, multi-line string:
    each list element on its own line, and each closing parenthesis on its
    own line directly below its opening one. Not meant to be pretty -- it
    makes a misplaced parenthesis easy to spot. But a list (or vector) with
    no sublists, and no more than PRETTY_PRINT_ONE_LINE_LIMIT elements, is
    printed on one line, as (a b c): there is nothing in it to match up.

    Also used to show a procedure's or macro's definition (see
    reconstruct_procedure_source), rebuilt from its parsed parameters and
    body -- so comments and the original formatting aren't kept."""
    lines = ['']

    def col():
        return len(lines[-1])

    def emit_text(s):
        lines[-1] += s

    def break_line(indent):
        lines.append(' ' * indent)

    def is_short_list_of_atoms(x):
        """Whether x is a list or vector of at most the limit's elements,
        none of them a list or vector."""
        if isinstance(x, LispVector):
            items = list(x.items)
        else:
            items, p = [], x
            while isinstance(p, Pair):
                items.append(p.car)
                p = p.cdr                   # (a dotted list's tail is an atom, too)
        return (len(items) <= PRETTY_PRINT_ONE_LINE_LIMIT
                and not any(isinstance(item, (Pair, LispVector, LispHashTable)) for item in items))

    def write(x):
        if isinstance(x, (Pair, LispVector)) and is_short_list_of_atoms(x):
            emit_text(to_string(x))
        elif isinstance(x, Pair):
            open_col = col()
            emit_text('(')
            p = x
            first = True
            while isinstance(p, Pair):
                if not first:
                    break_line(open_col + 1)
                write(p.car)
                first = False
                p = p.cdr
            if p is not NIL:
                break_line(open_col + 1)
                emit_text('. ')
                write(p)
            break_line(open_col)
            emit_text(')')
        elif isinstance(x, LispVector):
            open_col = col()
            emit_text('#(')
            first = True
            for item in x.items:   # see to_string's LispVector branch for why not .tolist()
                if not first:
                    break_line(open_col + 2)
                write(item)
                first = False
            break_line(open_col + 1)  # align under the '(' of '#(', not the '#'
            emit_text(')')
        elif isinstance(x, LispHashTable) and x.table:
            open_col = col()
            emit_text('#H(')
            first = True
            for key, value in x.table.items():      # each entry as hash-table->alist has it, (key . value)
                if not first:
                    break_line(open_col + 3)
                write(Pair(key, value))
                first = False
            break_line(open_col + 2)  # align under the '(' of '#H(', not the '#'
            emit_text(')')
        else:
            emit_text(to_string(x))

    write(expr)
    return "\n".join(lines)


def _param_spec_from(params, rest_param, keyword_specs=(), optional_specs=()):
    """Rebuild the source form of a parameter list from (params, rest_param,
    keyword_specs, optional_specs) -- the reverse of parse_params()."""
    def spec_items(specs):
        return [Pair(name, Pair(default_expr, NIL)) if default_expr is not None else name
                for name, default_expr in specs]

    items = list(params)
    if optional_specs:
        items += [Symbol("&optional")] + spec_items(optional_specs)
    if keyword_specs:
        return list_to_pairs(items + [Symbol("&key")] + spec_items(keyword_specs))
    if rest_param is None:
        return list_to_pairs(items)
    if not items:
        return rest_param
    if optional_specs:                  # (a &optional b &rest r): a dot could not follow &optional's items
        return list_to_pairs(items + [Symbol("&rest"), rest_param])
    spec = rest_param
    for p in reversed(items):
        spec = Pair(p, spec)
    return spec


def reconstruct_procedure_source(proc, name=None):
    """(lambda (params...) body...) for a Procedure -- or, given a name,
    (define (name params...) body...)."""
    param_spec = _param_spec_from(proc.params, proc.rest_param, proc.keyword_specs, proc.optional_specs)
    body = list_to_pairs(proc.body)
    if name is not None:
        return Pair(Symbol("define"), Pair(Pair(name, param_spec), body))
    return Pair(Symbol("lambda"), Pair(param_spec, body))


def closure_variables(proc):
    """The variables that the function proc uses of the place where it was made, when that is inside a function or a
    let, not at the top level: a closure's. Its printed code, #.(lambda ...), doesn't have their values, so the function
    that the code makes when it is read back looks them up at the top level instead. [] for a function made at the top
    level, for one that uses only its own parameters and the top-level variables, and for a builtin.

    It is found by looking at the names in the code (except what is quoted): a name that is a variable of the place the
    function was made counts, even where an inner let or lambda of the function's own makes it a variable of its own."""
    if not isinstance(proc, Procedure):
        return []
    own = set(proc.params) | {name for name, _ in proc.optional_specs} | {name for name, _ in proc.keyword_specs}
    if proc.rest_param is not None:
        own.add(proc.rest_param)
    code = list(proc.body) + [default for _, default in proc.optional_specs + proc.keyword_specs if default is not None]
    found = []
    for name in _symbols_in(code):
        if name in own:
            continue
        scope = proc.env
        while scope.outer is not None:      # each scope it was made inside, up to (and not counting) the top level
            if name in scope:
                found.append(name)
                break
            scope = scope.outer
    return found


def _symbols_in(code):
    """The symbols in code, a list of forms, each once, in the order they first appear: not keywords, and not what is
    quoted, (quote ...)."""
    found, seen = [], set()
    to_look_at = list(reversed(code))
    while to_look_at:
        x = to_look_at.pop()
        if isinstance(x, Symbol) and not isinstance(x, Keyword):
            if x not in seen:
                seen.add(x)
                found.append(x)
        elif isinstance(x, Pair) and not (isinstance(x.car, Symbol) and x.car == "quote"):
            items, p = [], x
            while isinstance(p, Pair):
                items.append(p.car)
                p = p.cdr
            items.append(p)                 # (the tail of a dotted list, or '())
            to_look_at.extend(reversed(items))
    return found


def reconstruct_macro_source(macro, name=None):
    """(defmacro name (params...) body...) for a Macro. A Macro doesn't know
    the name it's bound to, so pass it in."""
    param_spec = _param_spec_from(macro.params, macro.rest_param, macro.keyword_specs, macro.optional_specs)
    body = list_to_pairs(macro.body)
    return Pair(Symbol("defmacro"),
                Pair(name if name is not None else Symbol("<anonymous>"),
                     Pair(param_spec, body)))


# ---------------------------------------------------------------------------
# Profiling
# ---------------------------------------------------------------------------
#
# (profile 'f) has the evaluator count the calls of the functions named f, and time them. It costs a
# program that isn't being profiled one test of _profiling for each call. The Lisp-callable functions
# are in lisp_profile.py.
#
#   COUNTING -- a call of a profiled function adds to its count when it begins.
#   TIMING   -- a call of a user-defined function also leaves a PROFILE frame on the control stack,
#     under the call's CALL frame, and the frame stops the clock when the function returns. A
#     function's total time is the time in all of its calls (a call inside a call of the same function
#     isn't counted twice); its own time is that less the time in calls of other profiled functions,
#     which the call being timed is told about through the `active` list, the profiled calls in progress.
#     A built-in function is timed around the Python call.
#   TAIL CALLS -- a function that tail-calls itself is still a loop that uses no more stack: the
#     frame of the call already in progress times all of them. One that tail-calls another
#     profiled function leaves a frame for each change of function.
#   ERRORS -- a call that an error, a throw, or a return-from leaves ends then: unwind() stops its clock.

class ProfileEntry:
    """What is known of one profiled function: its name, whether it's timed, and the numbers."""

    def __init__(self, name, timed):
        self.name = name
        self.timed = timed
        self.calls = 0
        self.total = 0.0        # seconds in all of its calls, with what they call
        self.own = 0.0          # seconds in them, less the calls of other profiled functions


class ProfileState:
    """The functions being profiled. There's one, profile_state, shared by the whole process, like
    debug_state; tests clear it."""

    def __init__(self):
        self.clear()

    def clear(self):
        self.procedures = {}    # name -> ProfileEntry, for functions you define: found by name, wherever
        self.builtins = {}      # id(function) -> ProfileEntry, for the built-in functions
        self.functions = {}     # id(function) -> the function, so that its id can't be reused
        self.active = []        # [entry, time in profiled calls made from it, inside a call of the same function]
                                # for each timed call in progress, innermost last

    def add(self, what, timed):
        """Start profiling what resolve() in lisp_profile.py found: ('procedure', name) or ('builtin', function, name)."""
        if what[0] == "procedure":
            table, key = self.procedures, what[1]
        else:
            table, key = self.builtins, id(what[1])
            self.functions[key] = what[1]
        if key in table:
            table[key].timed = timed
        else:
            table[key] = ProfileEntry(what[-1], timed)

    def remove(self, what):
        if what[0] == "procedure":
            self.procedures.pop(what[1], None)
        else:
            self.builtins.pop(id(what[1]), None)
            self.functions.pop(id(what[1]), None)

    def reset_counts(self):
        for entry in self.entries():
            entry.calls, entry.total, entry.own = 0, 0.0, 0.0
        self.active.clear()

    def entries(self):
        return list(self.procedures.values()) + list(self.builtins.values())


profile_state = ProfileState()


class CoverageState:
    """Which functions were defined, and which called, while coverage was on (see lisp_coverage.py). There's one, coverage_state, shared by
    the whole process, like profile_state; tests clear it.

    Coverage rides on the profiler's one test of _profiling for each call: switching it on sets _profiling, so a program that isn't being covered
    pays nothing more than it does for the profiler."""

    def __init__(self):
        self.on = False
        self.files = []         # the files being loaded now, innermost last (not forgotten by clear: it is not what was found)
        self.clear()

    def clear(self):
        self.defined = {}       # label -> (the procedure, the file it was defined in): the latest definition of each function
        self.calls = {}         # id(procedure) -> how many times it was called


coverage_state = CoverageState()
_profiling = False      # whether any function is being profiled, or covered: change ONLY via set_profiling()


def set_profiling():
    """Note whether anything is being profiled, or covered, now, after profile_state or coverage_state changed."""
    global _profiling
    _profiling = bool(profile_state.procedures or profile_state.builtins or coverage_state.on)


def _coverage_defined(procedure, label, env):
    """A function was defined, by define or defmethod: note it if coverage is on, and it is a top-level one (a function made inside another
    is made again on every call of it, so it is left out). The latest definition of a name is the one that counts."""
    if coverage_state.on and env.outer is None:
        coverage_state.defined[label] = (procedure, coverage_state.files[-1] if coverage_state.files else None)


def _begin_timing(entry):
    """Start the clock for a call of a timed function: [record, start, depth] for _end_timing."""
    active = profile_state.active
    if len(active) > 10000:         # left behind by calls that ended in errors
        active.clear()
    record = [entry, 0.0, any(r[0] is entry for r in active)]
    active.append(record)
    return record, time.perf_counter(), len(active) - 1


def _end_timing(record, start, depth):
    """A timed call ended: add its time to its function, and to the time its caller spent in profiled calls."""
    elapsed = time.perf_counter() - start
    active = profile_state.active
    if depth < len(active) and active[depth] is record:     # (it isn't there after a generator was paused inside the call)
        del active[depth:]
    entry = record[0]
    if not record[2]:
        entry.total += elapsed
    entry.own += elapsed - record[1]
    if active:
        active[-1][1] += elapsed


def _profile_enter(proc, below=None):
    """A call of a user-defined function begins (its CALL frame is about to be pushed). Count it if it is
    profiled and, if it's timed, return the PROFILE frame to push under its CALL frame -- unless it's a tail
    call of the function whose PROFILE frame is `below`, which already times it."""
    if coverage_state.on and isinstance(proc, Procedure):
        coverage_state.calls[id(proc)] = coverage_state.calls.get(id(proc), 0) + 1
    entry = profile_state.procedures.get(proc.name) if proc.name is not None else None
    if entry is None:
        return None
    entry.calls += 1
    if not entry.timed or (below is not None and below[0] == 'PROFILE' and below[1][0] is entry):
        return None
    return ('PROFILE',) + _begin_timing(entry)


def _call_builtin_profiled(proc, args):
    """Call the built-in function with the arguments, counting and timing the call if it's profiled."""
    entry = profile_state.builtins.get(id(proc))
    if entry is None:
        return proc(*args)
    entry.calls += 1
    if not entry.timed:
        return proc(*args)
    record, start, depth = _begin_timing(entry)
    try:
        return proc(*args)
    finally:
        _end_timing(record, start, depth)


# ---------------------------------------------------------------------------
# Debugging: breakpoints, the debug hook, and the debug REPL
# ---------------------------------------------------------------------------
#
# The program STOPS at a breakpoint. There are three kinds, and each calls
# stop_program():
#
#   'break'       a procedure with a (break ...) on its name was just entered
#                 (check_breakpoint, called where the evaluator enters procedures)
#   'breakpoint'  a (breakpoint) form was reached
#   'error'       an error just happened, with (break-on-error #t) on
#                 (stop_on_error, called by unwind before the calls are gone)
#
# What a stop does depends on whether a debug hook is registered
# (set-debug-hook!). With none, the debug REPL opens. With one, the hook is
# called, and it decides: it can print something, look around with (locals),
# and either call (debug-repl) to open the debug REPL, (abort) to give up, or
# just return, and the program carries on.
#
# The Lisp-callable functions for all this are in lisp_debug.py.

class DebugState:
    """What the debugger is keeping track of. There's one, debug_state, shared
    by the whole process -- like the verbosity level -- and tests reset it."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.breakpoints = {}        # name of a procedure -> the condition to test when it's entered
                                     # (an expression, evaluated in its scope), or None for always
        self.hook = None             # the procedure registered with set-debug-hook!, or None
        self.break_on_error = False  # whether an error stops the program where it happened
        self.pauses = []             # a Pause for each stop in progress, innermost last
        self.hook_running = False    # True while the hook runs: the calls it makes don't stop


debug_state = DebugState()


class Pause:
    """Where the program is stopped: why (kind: 'break', 'breakpoint', or
    'error'), what (name, and the arguments as a Python list), and the
    environment to look around in -- for a procedure, the scope its
    parameters are bound in. For a 'breakpoint', name is the message given to
    (breakpoint), or '(); for an 'error', it's the error message."""

    def __init__(self, kind, name, args, env):
        self.kind = kind
        self.name = name
        self.args = args
        self.env = env


def current_pause():
    """The innermost stop in progress, or None if the program isn't stopped."""
    return debug_state.pauses[-1] if debug_state.pauses else None


def check_breakpoint(proc, args, env):
    """A procedure has just been entered, with its parameters bound in env. Stop
    if there's a breakpoint on its name, unless the breakpoint has a condition
    that's false here."""
    if not debug_state.breakpoints or proc.name not in debug_state.breakpoints:
        return
    if debug_state.hook_running:
        return
    condition = debug_state.breakpoints[proc.name]
    if condition is not None and not is_true(seval(condition, env)):
        return
    stop_program("break", proc.name, args, env)


def will_be_caught(exc):
    """Whether a catch-error that is running will catch the error: one that catches every error, or its kind."""
    return any(catches_error(frame, exc) for stack in _active_stacks for frame in stack)


def stop_on_error(exc, env):
    """An error has stopped the innermost seval(), and break-on-error is on:
    stop where it happened, before the calls it's unwinding are gone. Not for an error that a catch-error will handle, one
    that happens while the debugger is already stopped, one already stopped for
    at a deeper level, or running out of stack (no room left to debug in)."""
    if will_be_caught(exc) or debug_state.pauses or isinstance(exc, RecursionError):
        return
    if getattr(exc, "lisp_stopped", False):
        return
    try:
        exc.lisp_stopped = True
    except AttributeError:      # an exception type that won't take attributes
        pass
    stop_program("error", LispString(str(exc)), [], _env_at_error(exc, env))


def _env_at_error(exc, default):
    """The environment the evaluator was working in when exc was raised. The
    evaluator loop keeps it in a local variable, cur_env, which is still there
    in the exception's traceback. `default` is used if it can't be found."""
    env = default
    tb = exc.__traceback__
    while tb is not None:
        if tb.tb_frame.f_code is _run_eval_loop.__code__:
            env = tb.tb_frame.f_locals.get("cur_env", env)
        tb = tb.tb_next
    return env


def stop_program(kind, name, args, env):
    """The program has reached a breakpoint: see the comment at the top of this
    section. `args` is a Python list. Returns when the program is to carry on."""
    if debug_state.hook_running:
        return          # the hook itself is running: what it does can't stop again
    pause = Pause(kind, name, args, env)
    debug_state.pauses.append(pause)
    try:
        if debug_state.hook is None:
            print_stop(pause)
            open_debug_repl()
        else:
            was_running = debug_state.hook_running
            debug_state.hook_running = True
            try:
                apply_proc(debug_state.hook, [Symbol(kind), name, list_to_pairs(args)])
            finally:
                debug_state.hook_running = was_running
    finally:
        debug_state.pauses.pop()


def print_stop(pause):
    """Say where the program stopped, as it's printed when there's no hook."""
    if pause.kind == "break":
        arg_texts = ", ".join(to_string(a) for a in pause.args)
        print("--- break: entering %s(%s) ---" % (pause.name, arg_texts))
    elif pause.kind == "error":
        print("--- error: %s ---" % (pause.name,))
    elif pause.name is not NIL:
        print(to_display_string(pause.name))


def open_debug_repl():
    """Open the debug REPL at the innermost stop. This is (debug-repl), which is
    also what a stop does when there's no hook."""
    pause = current_pause()
    if pause is None:
        raise LispError("debug-repl: the program isn't stopped anywhere. (debug-repl) is for "
                        "a debug hook; to stop in your own code, write (breakpoint).")
    label = str(pause.name) if pause.kind == "break" else pause.kind
    resume = "lets the error go on" if pause.kind == "error" else "resumes"
    was_running = debug_state.hook_running
    debug_state.hook_running = False        # calls made in the REPL should stop, as they would anywhere
    try:
        debug_repl_function(pause.env, label, resume)
    finally:
        debug_state.hook_running = was_running


def visible_variables(env):
    """The variables visible from env, innermost scope first, as a Lisp
    association list of (name . value) -- leaving out the global ones, and the
    hidden %names the evaluator makes for itself. A name hidden by an inner
    scope's variable of the same name is left out."""
    found = []
    seen = set()
    scope = env
    while scope.outer is not None:      # the global environment is the one with no outer
        for name, value in scope.items():
            if name not in seen and not str(name).startswith("%"):
                seen.add(name)
                found.append(Pair(name, value))
        scope = scope.outer
    return list_to_pairs(found)


DEBUG_REPL_MAX_CHARS = 2000     # a longer result is cut off, so a big vector can't flood the console


def debug_repl(env, label="debug", resume="resumes"):
    """A nested REPL, opened at a stop. What you type is evaluated in `env` --
    the actual environment where the program stopped, so you can inspect, and
    set!, the stopped procedure's own variables. Commands:

      (continue)   or (exit), or Ctrl-D: resume the program
      (abort)      abandon the computation and go back to the top level
      (locals)     the variables you can see, with their values
      (backtrace)  the chain of calls that led here

    It reads from the console with input(). (A Jupyter kernel replaces it with
    one made of widgets: see set_debug_repl and lisp_jupyter_debug.py.)"""
    print("--- %s: debug REPL -- (continue) %s, (abort) abandons the computation, "
          "(locals) shows the variables ---" % (label, resume))
    buffer = ""
    while True:
        try:
            line = input("  ... " if buffer else "%s> " % label)
        except EOFError:
            print()
            break
        buffer += line + "\n"
        if buffer.count("(") <= buffer.count(")"):
            resume_now = False
            try:
                for expr in parse(buffer):
                    if isinstance(expr, Pair) and expr.car in (Symbol("continue"), Symbol("exit")):
                        resume_now = True
                        break
                    result = seval(expr, env)
                    print(cut_off(to_string(result)))
            except Exception as e:
                print(format_error_report(e), end="")
            buffer = ""
            if resume_now:
                break
    print("--- %s: resuming ---" % label)


def cut_off(text):
    """text, or its first DEBUG_REPL_MAX_CHARS characters and a note. (The debug
    REPLs use it, so a big vector can't flood the screen.)"""
    if len(text) <= DEBUG_REPL_MAX_CHARS:
        return text
    return "%s ... [%d more characters]" % (text[:DEBUG_REPL_MAX_CHARS], len(text) - DEBUG_REPL_MAX_CHARS)


# The function that opens the debug REPL at a stop: debug_repl, which reads the
# console, unless a front end that has no console installs one of its own. It
# is called with (env, label, resume), as debug_repl is, and returns when the
# program is to resume; to abandon the computation it raises LispAbort.
debug_repl_function = debug_repl


def set_debug_repl(function):
    """Open the debug REPL with `function(env, label, resume)` from now on.
    Returns the function it replaces. The Jupyter kernel uses this to install
    the REPL made with ipywidgets (lisp_jupyter_debug.py)."""
    global debug_repl_function
    previous = debug_repl_function
    debug_repl_function = function
    return previous


# ---------------------------------------------------------------------------
# Running a file of Lisp source
# ---------------------------------------------------------------------------

def run_file(path, env):
    """Evaluates the forms of the Lisp file at path, in env, and returns the value of the last one ('() if it has none)."""
    with open(path) as f:
        text = f.read()
    coverage_state.files.append(path)           # (for coverage: what file a function is defined in)
    value = NIL
    try:
        for expr in parse(text):
            value = seval(expr, env)
    finally:
        coverage_state.files.pop()
    return value

