"""Tables for the Lisp interpreter: select, filter, sort, group, join, and
summarize rows of data.

A TABLE is a list of (name . vector) columns, all the same length -- the
shape sqlite-query, load-csv, and tastytrade-option-chain return, and
display-table and write-columns-csv accept. There's no separate table
type: a table is ordinary Lisp data, so (car table) is its first column
and (table-column table "balance") is the vector named "balance".
table-rows gives the same data a row at a time (see "Rows", below).

Every function returns a new table and leaves its argument unchanged.
Rows are picked out with MASKS -- vectors of 1 and 0 made by comparing
vectors, e.g.
    (table-filter loans (> (table-column loans "balance") 100000))
All the work is done with numpy on whole columns, so tables of millions
of rows are practical.
"""

import contextlib
import numpy as np

from lisp_core import (
    Keyword, LispDate, LispError, LispHashTable, LispString, LispStruct, LispStructType, LispVector, NIL, Pair,
    Procedure, Symbol,
    _brief, _lisp_scalar, apply_proc, is_true, keyword_options, list_to_pairs, pairs_to_list, to_display_string, to_string, parse_date_text,
)
from lisp_vector_math import factorize, floats_of, is_number, missing_mask, to_vector, truth_of


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

HIDDEN = "hide"                 # the format that leaves a column out of display-table and google-sheet


def format_specs(formats, who):
    """The formats that display-table and google-sheet take -- a list of
    (name spec), or (name . spec) -- as a dict from column name to spec. A
    format for a column the table doesn't have is simply not used, so one
    list of formats can serve every view of the same data. The spec hide (a
    symbol, or the string "hide") becomes "hide", like any other spec; and
    so does no spec: (name) is the same as (name hide)."""
    specs = {}
    p = formats
    while isinstance(p, Pair):
        entry = p.car
        if not isinstance(entry, Pair):
            raise LispError('%s: each format must be (name spec), such as ("balance" ",.2f"), or (name), to leave '
                            'the column out -- not %s' % (who, _brief(entry)))
        spec = entry.cdr.car if isinstance(entry.cdr, Pair) else entry.cdr
        specs[str(entry.car)] = HIDDEN if spec is NIL else str(spec)
        p = p.cdr
    if p is not NIL:
        raise LispError("%s: the formats must be a list, not %s" % (who, _brief(formats)))
    return specs


def table_columns(table, name):
    """A table as a Python list of (column_name, LispVector) pairs, after
    checking it is one: a list of (name . vector), all the same length."""
    if not (table is NIL or isinstance(table, Pair)):
        raise LispError("%s: not a table -- a table is a list of (name . vector) columns, not %s"
                        % (name, _brief(table)))
    columns = []
    for entry in pairs_to_list(table):
        if not (isinstance(entry, Pair) and isinstance(entry.cdr, LispVector)):
            raise LispError("%s: not a table -- a table is a list of (name . vector) columns" % name)
        columns.append((str(entry.car), entry.cdr))
    lengths = sorted({len(v.items) for _, v in columns})
    if len(lengths) > 1:
        raise LispError("%s: the table's columns have different lengths: %s"
                        % (name, ", ".join(str(n) for n in lengths)))
    return columns


def make_table_value(columns):
    """A Lisp table from a Python list of (column_name, LispVector) pairs."""
    return list_to_pairs([Pair(LispString(n), v) for n, v in columns])


def row_count(columns):
    return len(columns[0][1].items) if columns else 0


def names_argument(names, name):
    """A column-names argument -- one name, or a list of names -- as a
    Python list of strings."""
    if isinstance(names, str):
        return [str(names)]
    if names is NIL or isinstance(names, Pair):
        result = [str(n) for n in pairs_to_list(names)]
        if not result:
            raise LispError("%s: expected at least one column name" % name)
        return result
    raise LispError("%s: expected a column name or a list of column names" % name)


def find_column(columns, column_name, name):
    for n, v in columns:
        if n == column_name:
            return v
    raise LispError("%s: no column named %r (the columns are: %s)"
                    % (name, column_name, ", ".join(n for n, _ in columns)))


def take_rows(columns, index):
    """The rows at positions `index` (a numpy array of row numbers)."""
    return [(n, LispVector(v.items[index])) for n, v in columns]


def take_with_missing(v, index):
    """v's values at positions `index`, where -1 means "no row": missing
    there (NaN for numbers, '() for strings and dates)."""
    missing = index < 0
    if not missing.any():
        return LispVector(v.items[index])
    if v.items.dtype != object:
        values = np.full(len(index), np.nan)
        values[~missing] = v.items[index[~missing]]
        return to_vector(values)
    values = np.empty(len(index), dtype=object)
    values[:] = None
    values[~missing] = v.items[index[~missing]]
    return LispVector(values)


def symbol_argument(x):
    """A symbol-or-string option such as 'left or "left", as a string."""
    return str(x).lower()


# ---------------------------------------------------------------------------
# Comparing values with :key and :test
# ---------------------------------------------------------------------------

# table-where, table-group-by, and table-join normally match values that are
# equal. Each takes two optional keyword arguments, as in Common Lisp, to say
# what matches instead:
#   :key f      a procedure of one value, applied to every value before it is
#               compared -- e.g. string-downcase, to ignore case. Values that
#               are equal after that match. f is applied once to each distinct
#               value, and the comparing is still done with numpy, so this is
#               fast on big tables.
#   :test p     a procedure of two values that says whether they match (the
#               values after :key, if there is one) -- e.g. numbers within a
#               tolerance. p is applied to pairs of distinct values, so this
#               is much slower than :key on big tables.

def comparison_options(options, who):
    """The :key and :test procedures among a builtin's trailing :name value
    arguments, as (key, test); None for one that isn't there."""
    given = keyword_options(options, ["key", "test"], who)
    for name, takes in (("key", "one value, such as string-downcase"), ("test", "two values, such as string=?")):
        procedure = given.get(name)
        if procedure is not None and not (isinstance(procedure, Procedure) or callable(procedure)):
            raise LispError("%s: :%s must be a procedure of %s, not %s" % (who, name, takes, _brief(procedure)))
    return given.get("key"), given.get("test")


def is_missing(value):
    """Whether a table value (a Lisp value, as column_values gives) is missing."""
    return value is None or (isinstance(value, float) and value != value)


def keyed_values(values, key, who):
    """(key v) for each v in values, a list of table values. key is applied
    once to each distinct value, and never to a missing one; that stays missing
    (None). key must return a number, a string, or a date -- or '(), which
    is missing."""
    keyed_by_value = {}
    keyed = []
    for v in values:
        if is_missing(v):
            keyed.append(None)
            continue
        if v not in keyed_by_value:
            result = apply_proc(key, [v])
            if result is NIL:
                result = None
            elif not (is_number(result) or isinstance(result, (LispString, LispDate))):
                raise LispError("%s: :key must return a number, string, or date, but it returned %s for %s"
                                % (who, _brief(result), _brief(v)))
            keyed_by_value[v] = result
        keyed.append(keyed_by_value[v])
    return keyed


def keyed_vector(vector, key, who):
    """A vector of (key v) for each value v in the vector (see keyed_values)."""
    keyed = keyed_values(column_values(vector), key, who)
    if all(is_number(v) for v in keyed if v is not None):
        keyed = [float("nan") if v is None else v for v in keyed]       # numbers are missing as NaN
    return LispVector(keyed)


def values_match(test, a, b):
    """Whether (test a b) is true. A missing value is never given to the
    test: it matches only another missing value, as it does with no test."""
    if is_missing(a) or is_missing(b):
        return is_missing(a) and is_missing(b)
    return is_true(apply_proc(test, [a, b]))


# ---------------------------------------------------------------------------
# Building and looking at tables
# ---------------------------------------------------------------------------

def make_table(*names_and_vectors):
    """(make-table name1 vector1 name2 vector2 ...) -- a table from
    alternating column names and vectors."""
    if len(names_and_vectors) % 2 != 0:
        raise LispError("make-table: expected name vector pairs, but got an odd number of arguments")
    columns = []
    for i in range(0, len(names_and_vectors), 2):
        column_name, vector = names_and_vectors[i], names_and_vectors[i + 1]
        if not isinstance(vector, LispVector):
            raise LispError("make-table: the value for column %s isn't a vector" % (column_name,))
        columns.append((str(column_name), vector))
    table = make_table_value(columns)
    table_columns(table, "make-table")      # checks that the columns are the same length
    return table


def is_table(x):
    """(table? x) -- #t if x is a table: a list of (name . vector) columns,
    all the same length."""
    try:
        table_columns(x, "table?")
        return x is NIL or isinstance(x, Pair)
    except LispError:
        return False


def table_head(table, n=10):
    """(table-head table [n]) -- the first n rows (default 10)."""
    columns = table_columns(table, "table-head")
    return make_table_value([(name, LispVector(v.items[:int(n)])) for name, v in columns])


def table_tail(table, n=10):
    """(table-tail table [n]) -- the last n rows (default 10)."""
    columns = table_columns(table, "table-tail")
    first = max(row_count(columns) - int(n), 0)
    return make_table_value([(name, LispVector(v.items[first:])) for name, v in columns])


def table_slice(table, start, end=None):
    """(table-slice table start [end]) -- rows start up to, but not
    including, end (default: to the last row)."""
    columns = table_columns(table, "table-slice")
    stop = None if end is None or end is NIL else int(end)
    return make_table_value([(name, LispVector(v.items[int(start):stop])) for name, v in columns])


LOOKING_BUILTINS = {
    "make-table": make_table,
    "table?": is_table,
    "table-column-names": lambda t: list_to_pairs([LispString(n) for n, _ in table_columns(t, "table-column-names")]),
    "table-column": lambda t, column: find_column(table_columns(t, "table-column"), str(column), "table-column"),
    "table-row-count": lambda t: row_count(table_columns(t, "table-row-count")),
    "table-head": table_head,
    "table-tail": table_tail,
    "table-slice": table_slice,
}


# ---------------------------------------------------------------------------
# Rows: a table seen one row at a time
# ---------------------------------------------------------------------------
#
# A table is stored as columns, which suits formulas over whole columns,
# such as (* balance rate). Some data is better seen a row at a time: each
# option in an option chain is a thing of its own. table-rows gives each row
# as a ROW, a struct whose slots are the table's columns, so
# (row-ref option "strike") reads one value, and (with-struct option ...)
# makes each column a variable. table-from-rows turns rows back into a
# table.

def row_type(column_names):
    """The struct type of a table's rows: one slot for each column, named
    after it. Rows print as #S(row :strike 450.0 ...)."""
    return LispStructType(Symbol("row"), [(Symbol(n), None) for n in column_names])


def column_values(v):
    """A column's values, as a Python list of Lisp values."""
    return [_lisp_scalar(x) for x in v.items]


def table_rows(table):
    """(table-rows table) -- the table's rows, in order, as a list of rows."""
    columns = table_columns(table, "table-rows")
    kind = row_type([n for n, _ in columns])
    slots = [Symbol(n) for n, _ in columns]
    values_by_column = [column_values(v) for _, v in columns]
    return list_to_pairs([LispStruct(kind, dict(zip(slots, values)))
                          for values in zip(*values_by_column)])


def table_row(table, i):
    """(table-row table i) -- row i (counting from 0), as a row."""
    columns = table_columns(table, "table-row")
    if isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < row_count(columns):
        raise LispError("table-row: there's no row %s -- the table has %d rows"
                        % (_brief(i), row_count(columns)))
    kind = row_type([n for n, _ in columns])
    return LispStruct(kind, {Symbol(n): _lisp_scalar(v.items[i]) for n, v in columns})


def struct_value(row, column_name, who):
    """The value in `row`'s column (slot) called column_name."""
    if not isinstance(row, LispStruct):
        raise LispError("%s: not a row: %s" % (who, _brief(row)))
    slot = Symbol(column_name)
    if slot not in row.values:
        raise LispError("%s: the row has no column %s -- its columns are %s"
                        % (who, column_name, ", ".join(str(s) for s, _ in row.struct_type.slots)))
    return row.values[slot]


def row_ref(row, column_name):
    """(row-ref row name) -- the value in the row's column called name (a
    string or a symbol)."""
    return struct_value(row, str(column_name), "row-ref")


def check_table_value(value, column_name, who):
    """A table holds numbers, strings, and dates, and '() for a missing value."""
    if value is None or is_number(value) or isinstance(value, (LispString, LispDate)):
        return
    raise LispError("%s: a table holds numbers, strings, and dates, not %s (in column %s)"
                    % (who, _brief(value), column_name))


def table_from_rows(rows, names=NIL):
    """(table-from-rows rows [names]) -- a table made from a list of rows.
    Each row is a row from table-rows or table-row (or any struct), whose
    slots become the columns; or a hash table, such as a JSON object
    becomes, whose keys become the columns; or a list of values, one per
    column, with the column names given as `names`. Given names, rows that
    are structs or hash tables keep just those columns, in that order. A
    column of numbers with '() in it holds NaN there, as a column read from
    a CSV file would."""
    who = "table-from-rows"
    row_list = pairs_to_list(rows)
    column_names = None if names is NIL else [str(n) for n in pairs_to_list(names)]
    if not row_list:
        return make_table_value([(n, LispVector([])) for n in column_names or []])
    if isinstance(row_list[0], LispHashTable):
        column_names, values_by_column = hash_table_columns(row_list, column_names, who)
    elif isinstance(row_list[0], LispStruct):
        if column_names is None:
            column_names = [str(slot) for slot, _ in row_list[0].struct_type.slots]
        values_by_column = [[struct_value(row, n, who) for row in row_list] for n in column_names]
    else:
        if column_names is None:
            raise LispError("%s: these rows are lists, so give the column names: "
                            "(table-from-rows rows names)" % who)
        values_by_column = [[] for _ in column_names]
        for row in row_list:
            if not (row is NIL or isinstance(row, Pair)):
                raise LispError("%s: a row must be a row (a struct) or a list, not %s" % (who, _brief(row)))
            values = pairs_to_list(row)
            if len(values) != len(column_names):
                raise LispError("%s: the row %s has %d values, but there are %d column names"
                                % (who, _brief(row), len(values), len(column_names)))
            for column, value in zip(values_by_column, values):
                column.append(value)
    for n, values in zip(column_names, values_by_column):
        for value in values:
            check_table_value(value, n, who)
    return make_table_value([(n, column_vector(values)) for n, values in zip(column_names, values_by_column)])


def hash_table_columns(rows, column_names, who):
    """The columns of a table made from rows that are hash tables -- JSON
    objects, say: (column_names, values_by_column). Without column_names,
    every key becomes a column, in the order the keys first appear; a row
    without a key has '() there. A key whose values include a hash table or
    a list (an object or array inside the JSON object) is left out, since a
    table can't hold those, and true and false become 1 and 0."""
    row_dicts = []
    for row in rows:
        if not isinstance(row, LispHashTable):
            raise LispError("%s: the first row is a hash table, so every row must be; not %s"
                            % (who, _brief(row)))
        row_dicts.append({str(key): value for key, value in row.table.items()})
    if column_names is None:
        column_names = []
        nested = set()
        for row in row_dicts:
            for key, value in row.items():
                if key not in column_names:
                    column_names.append(key)
                if isinstance(value, (LispHashTable, Pair)):
                    nested.add(key)
        column_names = [n for n in column_names if n not in nested]

    def table_value(value):
        if value is True or value is False:
            return int(value)
        return value
    return column_names, [[table_value(row.get(n)) for row in row_dicts] for n in column_names]


def table_or_rows(data, who):
    """data as a table: a table as it is, or a list of rows (structs) made
    into one with table-from-rows."""
    if isinstance(data, Pair) and isinstance(data.car, LispStruct):
        return table_from_rows(data)
    table_columns(data, who)        # an error, if it isn't a table either
    return data


ROW_VIEW_BUILTINS = {
    "table-rows": table_rows,
    "table-row": table_row,
    "row-ref": row_ref,
    "table-from-rows": table_from_rows,
}


def table_from_tuples(rows, names):
    """Rows (Python tuples or lists, a value for each name) as a table with
    these column names: text is Lisp text, None is missing, and a column of
    YYYY-MM-DD text is a column of dates (see column_vector)."""
    def lisp_value(value):
        return LispString(value) if isinstance(value, str) else value
    return make_table_value([(name, column_vector([lisp_value(row[j]) for row in rows]))
                             for j, name in enumerate(names)])


def column_vector(values):
    """A column's values (a Python list of Lisp values, with None -- '() --
    for a missing one) as a vector, read the way load-csv reads a CSV
    column: if every value that isn't missing is a number, a numeric vector
    with NaN for the missing ones; if every one is YYYY-MM-DD text, a vector
    of dates (SQLite has no date type, so sqlite-write-table stores dates
    that way); otherwise the values as they are, with '() for the missing
    ones. Used for query results, table-from-rows, and the option chain."""
    present = [v for v in values if v is not None]
    if present and len(present) < len(values) and \
            all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in present):
        return LispVector([float("nan") if v is None else v for v in values])
    if present and all(isinstance(v, str) for v in present):
        dates = [parse_date_text(v) for v in present]
        if all(d is not None for d in dates):
            return LispVector([None if v is None else parse_date_text(v) for v in values])
    return LispVector(values)


# ---------------------------------------------------------------------------
# Choosing and changing columns
# ---------------------------------------------------------------------------

def table_select(table, names):
    """(table-select table names) -- just the named columns, in the order
    given."""
    columns = table_columns(table, "table-select")
    return make_table_value([(n, find_column(columns, n, "table-select"))
                             for n in names_argument(names, "table-select")])


def table_drop_columns(table, names):
    """(table-drop-columns table names) -- every column except the named ones."""
    columns = table_columns(table, "table-drop-columns")
    drop = names_argument(names, "table-drop-columns")
    for n in drop:
        find_column(columns, n, "table-drop-columns")
    return make_table_value([(n, v) for n, v in columns if n not in drop])


def table_add_column(table, column_name, values):
    """(table-add-column table name values) -- the table with a column
    added at the end, or replaced if it already has one by that name.
    values is a vector with one value per row, or a single value to use in
    every row."""
    columns = table_columns(table, "table-add-column")
    n_rows = row_count(columns)
    if isinstance(values, LispVector):
        if columns and len(values.items) != n_rows:
            raise LispError("table-add-column: the table has %d rows, but the vector has %d values"
                            % (n_rows, len(values.items)))
        vector = values
    else:
        vector = LispVector([values] * n_rows)
    column_name = str(column_name)
    if any(n == column_name for n, _ in columns):
        return make_table_value([(n, vector if n == column_name else v) for n, v in columns])
    return make_table_value(columns + [(column_name, vector)])


def table_add_columns(table, columns):
    """(table-add-columns table columns) -- the table with each of the columns added, as table-add-column adds one.
    columns is a list of (name . values) pairs: (list (cons "T" t) (cons "K" k))."""
    for entry in pairs_to_list(columns):
        if not isinstance(entry, Pair):
            raise LispError("table-add-columns: columns is a list of (name . values) pairs, not %s" % _brief(entry))
        table = table_add_column(table, entry.car, entry.cdr)
    return table


def table_rename_column(table, old_name, new_name):
    """(table-rename-column table old new) -- the table with one column renamed."""
    columns = table_columns(table, "table-rename-column")
    find_column(columns, str(old_name), "table-rename-column")
    return make_table_value([(str(new_name) if n == str(old_name) else n, v) for n, v in columns])


COLUMN_BUILTINS = {
    "table-select": table_select,
    "table-drop-columns": table_drop_columns,
    "table-add-column": table_add_column,
    "table-add-columns": table_add_columns,
    "table-rename-column": table_rename_column,
}


# ---------------------------------------------------------------------------
# Choosing and ordering rows
# ---------------------------------------------------------------------------

def table_filter(table, mask):
    """(table-filter table mask) -- just the rows where the mask is true (a
    vector of 1 and 0, one per row, as the vector comparisons make)."""
    columns = table_columns(table, "table-filter")
    keep = truth_of(mask, "table-filter")
    if len(keep) != row_count(columns):
        raise LispError("table-filter: the table has %d rows, but the mask has %d values"
                        % (row_count(columns), len(keep)))
    return make_table_value(take_rows(columns, np.flatnonzero(keep)))


def table_where(table, column_name, value, *options):
    """(table-where table column value [:key f] [:test predicate]) -- just
    the rows whose column holds value -- or, if value is a list, any of its
    values. With :key, f is applied to the value and to every cell before
    they are compared. With :test, a cell matches when (predicate value
    cell) is true, instead of when it equals value."""
    columns = table_columns(table, "table-where")
    key, test = comparison_options(options, "table-where")
    wanted = pairs_to_list(value) if isinstance(value, Pair) else [value]
    values = column_values(find_column(columns, str(column_name), "table-where"))
    if key is not None:
        wanted, values = keyed_values(wanted, key, "table-where"), keyed_values(values, key, "table-where")
    if test is None:
        keep = [row for row, v in enumerate(values) if any(v == w for w in wanted)]
    else:
        # The test is applied once to each distinct value in the column, not to each row.
        matches = {}
        for v in values:
            if v not in matches:
                matches[v] = any(values_match(test, w, v) for w in wanted)
        keep = [row for row, v in enumerate(values) if matches[v]]
    return make_table_value(take_rows(columns, np.array(keep, dtype=np.int64)))


def table_sort(table, names, descending=False):
    """(table-sort table names [descending?]) -- the rows sorted by one
    column, or by several (the first name first, ties broken by the next).
    Ascending unless descending? is #t. Rows that tie stay in their
    original order. Missing values sort last (first if descending)."""
    columns = table_columns(table, "table-sort")
    keys = []
    for n in names_argument(names, "table-sort"):
        codes, _ = factorize(find_column(columns, n, "table-sort").items)
        keys.append(-codes if is_true(descending) else codes)
    # np.lexsort sorts by its LAST key first, so give it the keys reversed.
    order = np.lexsort(list(reversed(keys))) if row_count(columns) else np.arange(0)
    return make_table_value(take_rows(columns, order))


def table_append(*tables):
    """(table-append table1 table2 ...) -- the rows of each table, one table
    after another. The tables must have the same column names; the columns
    are matched by name, in the first table's order."""
    if not tables:
        raise LispError("table-append: expected at least one table")
    all_columns = [table_columns(t, "table-append") for t in tables]
    names = [n for n, _ in all_columns[0]]
    for columns in all_columns[1:]:
        if sorted(n for n, _ in columns) != sorted(names):
            raise LispError("table-append: the tables have different columns: %s and %s"
                            % (", ".join(names), ", ".join(n for n, _ in columns)))
    result = []
    for n in names:
        parts = [find_column(columns, n, "table-append").items for columns in all_columns]
        if any(len(p) for p in parts):
            parts = [p for p in parts if len(p)]        # a table with no rows has no say in the type
        if any(p.dtype == object for p in parts):
            result.append((n, LispVector(np.concatenate([p.astype(object) for p in parts]))))
        else:
            result.append((n, to_vector(np.concatenate(parts))))
    return make_table_value(result)


ROW_BUILTINS = {
    "table-filter": table_filter,
    "table-where": table_where,
    "table-sort": table_sort,
    "table-append": table_append,
}


# ---------------------------------------------------------------------------
# Grouping: one row per distinct key, with totals, averages, ...
# ---------------------------------------------------------------------------

def group_rows(key_vectors):
    """Put rows with equal key values into groups, sorted by key.
    Returns (order, starts, counts, key_values):
      order        row numbers, arranged group by group
      starts       where each group begins in `order`
      counts       how many rows each group has
      key_values   for each key column, a list of that key's value per group"""
    factorized = [factorize(v.items) for v in key_vectors]
    codes = np.stack([c for c, _ in factorized], axis=1)
    group_codes, group_of_row = np.unique(codes, axis=0, return_inverse=True)
    group_of_row = group_of_row.reshape(-1)
    order = np.argsort(group_of_row, kind="stable")
    counts = np.bincount(group_of_row, minlength=len(group_codes))
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]]).astype(np.int64)
    key_values = [[distinct[c] for c in group_codes[:, j]] for j, (_, distinct) in enumerate(factorized)]
    return order, starts, counts, key_values


def group_key_values(key_vectors, order, starts):
    """Each group's key values as Lisp values (what a :test predicate is
    given): a tuple per group, with one value for each key column."""
    columns = [column_values(v) for v in key_vectors]
    return [tuple(values[order[start]] for values in columns) for start in starts]


def merge_matching_groups(key_vectors, group_result, test):
    """group_rows' result (group_result) with groups whose keys match merged
    into one. Each group in turn joins the first earlier group whose key
    values match its own -- (test earlier-value this-value) is true for every
    key column -- or, if none does, starts a new group. A merged group shows
    its first group's key values, and has its rows in table order."""
    order, starts, counts, key_values = group_result
    values = group_key_values(key_vectors, order, starts)
    first_groups = []        # the group that began each merged group
    members = []             # the groups merged into each
    for g, value in enumerate(values):
        for m, first in enumerate(first_groups):
            if all(values_match(test, a, b) for a, b in zip(values[first], value)):
                members[m].append(g)
                break
        else:
            first_groups.append(g)
            members.append([g])
    rows = [np.sort(np.concatenate([order[starts[g]:starts[g] + counts[g]] for g in group])) for group in members]
    merged_counts = np.array([len(r) for r in rows], dtype=np.int64)
    merged_starts = np.concatenate([[0], np.cumsum(merged_counts)[:-1]]).astype(np.int64)
    merged_key_values = [[column[g] for g in first_groups] for column in key_values]
    return np.concatenate(rows), merged_starts, merged_counts, merged_key_values


def group_sums(values, starts):
    """The sum of each group's values (values already arranged by group),
    treating NaN as 0."""
    return np.add.reduceat(np.where(np.isnan(values), 0.0, values), starts)


# The functions table-group-by and stratify can summarize a group with.
# Those in WEIGHTED_FUNCTIONS need a weight column. percentile and
# weighted-percentile are written with the percentile: (percentile 90).
SUMMARY_FUNCTIONS = ("count", "sum", "mean", "weighted-mean", "median", "weighted-median",
                     "percentile", "weighted-percentile", "min", "max", "stdev",
                     "mode", "weighted-mode", "representative", "first", "last")
WEIGHTED_FUNCTIONS = ("weighted-mean", "weighted-median", "weighted-percentile", "weighted-mode")


def summary_function(spec, who):
    """A summary function as it's written -- a symbol such as weighted-mean,
    or (percentile p) or (weighted-percentile p) -- as (name, percent), percent
    being None except for a percentile."""
    if isinstance(spec, Pair):
        parts = pairs_to_list(spec)
        if len(parts) == 2 and str(parts[0]) in ("percentile", "weighted-percentile") \
                and is_number(parts[1]) and 0 <= parts[1] <= 100:
            return str(parts[0]), float(parts[1])
        raise LispError("%s: a percentile is written (percentile p) or (weighted-percentile p), with p "
                        "from 0 to 100 -- not %s" % (who, _brief(spec)))
    name = symbol_argument(spec)
    if name in ("percentile", "weighted-percentile"):
        raise LispError("%s: say which percentile, e.g. (%s 90)" % (who, name))
    if name not in SUMMARY_FUNCTIONS:
        raise LispError("%s: %s isn't a summary -- use one of %s, (percentile p), or "
                        "(weighted-percentile p)" % (who, name, ", ".join(
                            f for f in SUMMARY_FUNCTIONS if f not in ("percentile", "weighted-percentile"))))
    return name, None


def representative_values(column, order, starts, counts):
    """Each group's first value (in the table's order) that isn't missing: a
    value that stands for the group, for a column such as a state, where
    there's no sensible way to add or average."""
    arranged = column.items[order]
    missing = missing_mask(column)[order]
    results = []
    for s, c in zip(starts, counts):
        present = np.nonzero(~missing[s:s + c])[0]
        results.append(_lisp_scalar(arranged[s + present[0]]) if len(present) else None)
    return LispVector(fill_missing(results, column))


def mode_values(column, weights, order, starts, counts):
    """Each group's most common value -- or, given weights, the value with the
    most weight. A tie goes to the smallest value."""
    codes, distinct = factorize(column.items)
    arranged_codes = codes[order]
    missing = missing_mask(column)[order]
    arranged_weights = None if weights is None else np.nan_to_num(floats_of(weights, "mode")[order])
    results = []
    for s, c in zip(starts, counts):
        keep = ~missing[s:s + c]
        group_codes = arranged_codes[s:s + c][keep]
        if not len(group_codes):
            results.append(None)
            continue
        tally = np.bincount(group_codes, minlength=len(distinct),
                            weights=None if arranged_weights is None else arranged_weights[s:s + c][keep])
        results.append(_lisp_scalar(distinct[int(np.argmax(tally))]))
    return LispVector(fill_missing(results, column))


def fill_missing(results, column):
    """results, with None -- a group with no values -- as the column's own
    kind of missing value: NaN in a column of numbers, '() otherwise."""
    if column.items.dtype == object:
        return results
    return [float("nan") if r is None else r for r in results]


def group_percentiles(values, weights, starts, counts, percent):
    """Each group's percent-th percentile of `values` (arranged group by group;
    NaN is skipped). Without weights, interpolated between values, as numpy's
    percentile does (the 50th is the median). With weights, the smallest value
    at which the running total of weight, from the smallest value up, reaches
    percent% of the group's total weight."""
    results = []
    for s, c in zip(starts, counts):
        group = values[s:s + c]
        keep = ~np.isnan(group)
        if weights is not None:
            keep &= ~np.isnan(weights[s:s + c])
        group = group[keep]
        if not len(group):
            results.append(np.nan)
            continue
        if weights is None:
            results.append(np.percentile(group, percent))
            continue
        by_value = np.argsort(group, kind="stable")
        running_total = np.cumsum(weights[s:s + c][keep][by_value])
        if running_total[-1] <= 0:
            results.append(np.percentile(group, percent))
            continue
        position = np.searchsorted(running_total, running_total[-1] * percent / 100, side="left")
        results.append(group[by_value][min(position, len(group) - 1)])
    return np.array(results, dtype=np.float64)


def aggregate(function, column, weights, order, starts, counts, as_vector=to_vector, percent=None):
    """One aggregated column: `function` (see SUMMARY_FUNCTIONS) applied to
    each group's values; `percent` says which percentile, for a percentile.
    as_vector makes the numpy result a vector: to_vector, which stores
    numbers the way every vector does (see LispVector), unless the caller
    wants otherwise -- stratify keeps its few totals in full precision."""
    if function == "count":
        return as_vector(counts)
    if function == "representative":
        return representative_values(column, order, starts, counts)
    if function in ("mode", "weighted-mode"):
        return mode_values(column, weights if function == "weighted-mode" else None, order, starts, counts)
    if function in ("first", "last"):
        arranged = column.items[order]
        return LispVector(arranged[starts if function == "first" else starts + counts - 1])
    if function in ("min", "max") and column.items.dtype == object:
        arranged = column.items[order].tolist()
        choose = min if function == "min" else max
        return LispVector([choose([x for x in arranged[s:s + c] if not is_missing(x)] or [NIL])
                           for s, c in zip(starts, counts)])
    if np.issubdtype(column.items.dtype, np.integer) and function in ("sum", "min", "max"):
        integers = column.items.astype(np.int64)[order]          # no missing values to skip
        reduce = {"sum": np.add, "min": np.minimum, "max": np.maximum}[function]
        return as_vector(reduce.reduceat(integers, starts))
    values = floats_of(column, "table-group-by")[order]
    present = (~np.isnan(values)).astype(np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        if function == "sum":
            return as_vector(group_sums(values, starts))
        if function == "mean":
            return as_vector(group_sums(values, starts) / np.add.reduceat(present, starts))
        if function == "weighted-mean":
            w = floats_of(weights, "table-group-by")[order]
            both = ~np.isnan(values) & ~np.isnan(w)
            numerator = np.add.reduceat(np.where(both, values * w, 0.0), starts)
            denominator = np.add.reduceat(np.where(both, w, 0.0), starts)
            return as_vector(numerator / denominator)
        if function == "min":
            return as_vector(np.fmin.reduceat(values, starts))
        if function == "max":
            return as_vector(np.fmax.reduceat(values, starts))
        if function in ("percentile", "weighted-percentile", "weighted-median"):
            w = None if function == "percentile" else floats_of(weights, "table-group-by")[order]
            return as_vector(group_percentiles(values, w, starts, counts, 50 if percent is None else percent))
        if function in ("median", "stdev"):
            results = []
            for s, c in zip(starts, counts):
                group = values[s:s + c]
                group = group[~np.isnan(group)]
                if function == "median":
                    results.append(np.median(group) if len(group) else np.nan)
                else:
                    results.append(group.std(ddof=1) if len(group) > 1 else np.nan)
            return as_vector(np.array(results, dtype=np.float64))
    raise LispError("table-group-by: unknown function %s" % function)


def table_group_by(table, keys, aggregations, *options):
    """(table-group-by table keys aggregations [:key f] [:test predicate]) --
    one row per distinct value of the key column(s), sorted by key, with the
    key columns followed by one column per aggregation. Each aggregation is a list
        (new-name function column)       e.g. ("total" sum "balance")
        (new-name weighted-mean column weight-column)
        (new-name count)
    where function is one of SUMMARY_FUNCTIONS (count is the rows in the
    group), or (percentile p) or (weighted-percentile p); the weighted ones
    need a weight column. Missing values are skipped. With :key, f is applied
    to the key values, rows whose results are equal go in one group, and the
    key columns show the results. With :test, key values that (predicate
    earlier-value later-value) calls a match go in one group, shown with its
    first key value in sorted order."""
    columns = table_columns(table, "table-group-by")
    key, test = comparison_options(options, "table-group-by")
    key_names = names_argument(keys, "table-group-by")
    key_vectors = [find_column(columns, n, "table-group-by") for n in key_names]
    if key is not None:
        key_vectors = [keyed_vector(v, key, "table-group-by") for v in key_vectors]
    specs = []
    for spec in pairs_to_list(aggregations):
        parts = pairs_to_list(spec) if isinstance(spec, Pair) else []
        if len(parts) < 2:
            raise LispError("table-group-by: each aggregation is (new-name function [column [weights]]), "
                            "got %r" % (spec,))
        function, percent = summary_function(parts[1], "table-group-by")
        column = find_column(columns, str(parts[2]), "table-group-by") if len(parts) > 2 else None
        weights = find_column(columns, str(parts[3]), "table-group-by") if len(parts) > 3 else None
        if column is None and function != "count":
            raise LispError("table-group-by: %s needs a column: (%s %s column)" % (function, parts[0], function))
        if function in WEIGHTED_FUNCTIONS and weights is None:
            raise LispError("table-group-by: %s needs a weight column: "
                            "(%s %s column weight-column)" % (function, parts[0], to_string(parts[1])))
        specs.append((str(parts[0]), function, percent, column, weights))

    if row_count(columns) == 0:
        return make_table_value([(n, LispVector([])) for n in key_names] +
                                [(s[0], LispVector([])) for s in specs])
    group_result = group_rows(key_vectors)
    if test is not None:
        group_result = merge_matching_groups(key_vectors, group_result, test)
    order, starts, counts, key_values = group_result
    result = [(n, LispVector(values)) for n, values in zip(key_names, key_values)]
    for new_name, function, percent, column, weights in specs:
        result.append((new_name, aggregate(function, column, weights, order, starts, counts, percent=percent)))
    return make_table_value(result)


# ---------------------------------------------------------------------------
# A pivot table
# ---------------------------------------------------------------------------

def pivot_aggregation(spec, columns, who):
    """An aggregation as table-pivot is given it -- a summary function such as count or sum, or a list (function column [weight-column]),
    where the function is a symbol or (percentile p) -- as (function, percent, column, weights)."""
    if isinstance(spec, Pair):
        parts = pairs_to_list(spec)
        if str(parts[0]) in ("percentile", "weighted-percentile") and len(parts) == 2 and is_number(parts[1]):
            parts = [spec]                                      # (percentile 90), with no column: summary_function will say what is wrong
    else:
        parts = [spec]
    function, percent = summary_function(parts[0], who)
    column = find_column(columns, str(parts[1]), who) if len(parts) > 1 else None
    weights = find_column(columns, str(parts[2]), who) if len(parts) > 2 else None
    if column is None and function != "count":
        raise LispError("%s: %s needs a column: (%s \"column\")" % (who, function, function))
    if function in WEIGHTED_FUNCTIONS and weights is None:
        raise LispError("%s: %s needs a weight column: (%s \"column\" \"weights\")" % (who, function, function))
    return function, percent, column, weights


def group_numbers(vector):
    """Which group each row of the vector is in, in the order of the groups, sorted by value, with the value of each group: (group of each row, values)."""
    order, starts, counts, key_values = group_rows([vector])
    group_of_row = np.empty(len(vector.items), dtype=np.int64)
    for group, (start, count) in enumerate(zip(starts, counts)):
        group_of_row[order[start:start + count]] = group
    return group_of_row, key_values[0]


def heading_text(value):
    """The heading of a column of a pivot table, for a value of the key of the columns: the value as it is written, and `missing` for none."""
    if is_missing(value):
        return "missing"
    return to_display_string(value)


def table_pivot(table, rows, columns, aggregation, *options):
    """(table-pivot table rows columns aggregation [:row-key f] [:column-key f] [:row-total spec] [:column-total spec] [:total-name text] [:empty value]) --
    a table with a row for each distinct value of the column `rows`, a column for each distinct value of the column `columns`, and in each cell what the
    aggregation, applied to the rows of the table that go with it, gives. The aggregation is a summary function, a symbol such as count, or a list
    (function column [weight-column]), as table-group-by has them (without the new name): (sum "balance"), (weighted-mean "wac" "balance"). The rows
    and the columns are in order of their values."""
    who = "table-pivot"
    given = keyword_options(options, ["row-key", "column-key", "row-total", "column-total", "total-name", "empty"], who)
    table_cols = table_columns(table, who)
    row_name, column_name = str(rows), str(columns)
    row_vector, column_vector = find_column(table_cols, row_name, who), find_column(table_cols, column_name, who)
    for option in ("row-key", "column-key"):
        procedure = given.get(option)
        if procedure is not None and not (isinstance(procedure, Procedure) or callable(procedure)):
            raise LispError("%s: :%s must be a procedure of one value, such as (lambda (x) (round-to-nearest x 0.5)), not %s"
                            % (who, option, _brief(procedure)))
        if procedure is not None:
            if option == "row-key":
                row_vector = keyed_vector(row_vector, procedure, who)
            else:
                column_vector = keyed_vector(column_vector, procedure, who)
    function, percent, value_column, weights = pivot_aggregation(aggregation, table_cols, who)
    total_label = str(given.get("total-name", "total"))

    def total_spec(option):
        """What a total is of: None for none, the aggregation itself for #t, and otherwise the spec that was given."""
        spec = given.get(option)
        if spec is None or spec is False:
            return None
        if spec is True:
            return function, percent, value_column, weights
        return pivot_aggregation(spec, table_cols, who)

    row_total, column_total = total_spec("row-total"), total_spec("column-total")

    n = row_count(table_cols)
    row_of_row, row_values = group_numbers(row_vector) if n else (np.zeros(0, dtype=np.int64), [])
    column_of_row, column_values_ = group_numbers(column_vector) if n else (np.zeros(0, dtype=np.int64), [])
    headings = [heading_text(v) for v in column_values_]
    taken = [row_name] + headings + ([total_label] if row_total else [])
    if len(set(taken)) != len(taken):
        raise LispError("%s: two columns of the result are called %s: the values of %s are written as column headings, and the first column is %s%s"
                        % (who, [h for h in taken if taken.count(h) > 1][0], column_name, row_name,
                           ", then the total, " + total_label if row_total else ""))

    # the cells: the aggregation of the rows that go with each pair of a row value and a column value
    order, starts, counts, _ = group_rows([LispVector(row_of_row), LispVector(column_of_row)]) if n else (None, [], [], None)
    cells = aggregate(function, value_column, weights, order, starts, counts, percent=percent).items if n else np.zeros(0)
    numeric = cells.dtype != object
    default_empty = 0 if function in ("count", "sum") else (float("nan") if numeric else NIL)
    empty = given.get("empty", default_empty)
    if not (is_number(empty) or empty is NIL):
        raise LispError("%s: :empty is a number (or '()), not %s" % (who, _brief(empty)))
    grid = [[empty] * len(row_values) for _ in headings]                  # by column, then row
    for start, value in zip(starts, cells):
        first = order[start]
        grid[column_of_row[first]][row_of_row[first]] = value.item() if hasattr(value, "item") else value

    def summaries(spec, group_of_row):
        """The spec's aggregation over the rows of each group (the group of each row is given), in the order of the groups, as a list."""
        total_function, total_percent, total_column, total_weights = spec
        t_order, t_starts, t_counts, _ = group_rows([LispVector(group_of_row)])
        found = aggregate(total_function, total_column, total_weights, t_order, t_starts, t_counts, percent=total_percent).items
        return [v.item() if hasattr(v, "item") else v for v in found]

    row_keys = list(row_values)
    columns_out = [list(values) for values in grid]
    if row_total:
        columns_out.append(summaries(row_total, row_of_row) if n else [])
    if column_total:
        by_column = summaries(column_total, column_of_row) if n else []
        everything = summaries(row_total or column_total, np.zeros(n, dtype=np.int64))[0] if n else empty
        row_keys.append(LispString(total_label))
        for j, values in enumerate(columns_out):
            values.append(by_column[j] if j < len(headings) else everything)
    names = headings + ([total_label] if row_total else [])
    return make_table_value([(row_name, LispVector(row_keys))] + [(name, LispVector(values)) for name, values in zip(names, columns_out)])


# ---------------------------------------------------------------------------
# Joining two tables on matching key values
# ---------------------------------------------------------------------------

def matching_keys(left_vectors, right_vectors):
    """Number every row's key values so that rows with equal keys, on
    either side, get the same number. Returns (left_ids, right_ids)."""
    n_left = len(left_vectors[0].items)
    per_key = []
    for lv, rv in zip(left_vectors, right_vectors):
        if lv.items.dtype == object or rv.items.dtype == object:
            both = np.concatenate([lv.items.astype(object), rv.items.astype(object)])
        else:
            both = np.concatenate([lv.items, rv.items])
        codes, _ = factorize(both)
        per_key.append(codes)
    _, ids = np.unique(np.stack(per_key, axis=1), axis=0, return_inverse=True)
    ids = ids.reshape(-1)
    return ids[:n_left], ids[n_left:]


def join_rows_by_equal_keys(left_keys, right_keys, how):
    """Which rows a join puts together, when key values match by being equal.
    Returns (left_index, right_index): for each output row, the row of the
    left table and of the right table, or -1 for "no right row" (the left
    rows that have no match, when how is "left")."""
    n_left, n_right = len(left_keys[0].items), len(right_keys[0].items)
    if n_left and n_right:
        left_ids, right_ids = matching_keys(left_keys, right_keys)
    else:
        left_ids, right_ids = np.zeros(n_left, dtype=np.int64), np.ones(n_right, dtype=np.int64)

    # For each left row, the range [lo, hi) of right rows (in id order) that match it.
    right_order = np.argsort(right_ids, kind="stable")
    right_sorted = right_ids[right_order]
    lo = np.searchsorted(right_sorted, left_ids, side="left")
    hi = np.searchsorted(right_sorted, left_ids, side="right")
    matches = hi - lo
    rows_per_left = matches if how == "inner" else np.maximum(matches, 1)

    left_index = np.repeat(np.arange(n_left), rows_per_left)
    first_output = np.cumsum(rows_per_left) - rows_per_left
    nth_match = np.arange(len(left_index)) - np.repeat(first_output, rows_per_left)
    has_match = np.repeat(matches > 0, rows_per_left)
    right_index = np.full(len(left_index), -1, dtype=np.int64)
    right_index[has_match] = right_order[np.repeat(lo, rows_per_left)[has_match] + nth_match[has_match]]
    return left_index, right_index


def join_rows_by_test(left_keys, right_keys, how, test):
    """Which rows a join puts together (as join_rows_by_equal_keys returns
    them), when key values match by (test left-value right-value) being true
    for every key column. The test is applied to each pair of distinct key
    values, not to each pair of rows."""
    n_left, n_right = len(left_keys[0].items), len(right_keys[0].items)
    no_rows = np.zeros(0, dtype=np.int64)
    right_rows_of = [no_rows] * n_left            # for each left row, the right rows that match it
    if n_left and n_right:
        left_order, left_starts, left_counts, _ = group_rows(left_keys)
        right_order, right_starts, right_counts, _ = group_rows(right_keys)
        left_values = group_key_values(left_keys, left_order, left_starts)
        right_values = group_key_values(right_keys, right_order, right_starts)
        for g, left_value in enumerate(left_values):
            matching_groups = [h for h, right_value in enumerate(right_values)
                               if all(values_match(test, a, b) for a, b in zip(left_value, right_value))]
            rows = [right_order[right_starts[h]:right_starts[h] + right_counts[h]] for h in matching_groups]
            matching_rows = np.sort(np.concatenate(rows)) if rows else no_rows
            for row in left_order[left_starts[g]:left_starts[g] + left_counts[g]]:
                right_rows_of[row] = matching_rows

    counts = np.array([len(rows) for rows in right_rows_of], dtype=np.int64)
    rows_per_left = counts if how == "inner" else np.maximum(counts, 1)
    left_index = np.repeat(np.arange(n_left), rows_per_left)
    no_match = np.array([-1], dtype=np.int64)
    pieces = [rows if len(rows) else no_match for rows in right_rows_of if len(rows) or how == "left"]
    right_index = np.concatenate(pieces) if pieces else no_rows
    return left_index, right_index


def table_join(left, right, keys, *options):
    """(table-join left right keys [how] [:key f] [:test predicate]) --
    combine rows of two tables whose key column(s) match. Each output row is
    a left row followed by the matching right row's other columns. how is
    'inner (the default: only left rows with a match) or 'left (every left
    row; where there's no match, the right columns are missing). A left row
    matching several right rows appears once for each. Rows keep the left
    table's order. A right column with the same name as a left one gets
    "_right" added. Key values match when they are equal -- or, with :key,
    when (f value) is equal for both; or, with :test, when (predicate
    left-value right-value) is true for every key column."""
    how = "inner"
    if options and not isinstance(options[0], Keyword):
        how, options = options[0], options[1:]
    how = symbol_argument(how)
    if how not in ("inner", "left"):
        raise LispError("table-join: how must be 'inner or 'left, got %s" % how)
    key, test = comparison_options(options, "table-join")
    left_columns = table_columns(left, "table-join")
    right_columns = table_columns(right, "table-join")
    key_names = names_argument(keys, "table-join")
    left_keys = [find_column(left_columns, n, "table-join") for n in key_names]
    right_keys = [find_column(right_columns, n, "table-join") for n in key_names]
    if key is not None:
        left_keys = [keyed_vector(v, key, "table-join") for v in left_keys]
        right_keys = [keyed_vector(v, key, "table-join") for v in right_keys]

    if test is None:
        left_index, right_index = join_rows_by_equal_keys(left_keys, right_keys, how)
    else:
        left_index, right_index = join_rows_by_test(left_keys, right_keys, how, test)

    result = take_rows(left_columns, left_index)
    left_names = {n for n, _ in left_columns}
    for n, v in right_columns:
        if n in key_names:
            continue
        result.append((n + "_right" if n in left_names else n, take_with_missing(v, right_index)))
    return make_table_value(result)


# ---------------------------------------------------------------------------
# Summary statistics
# ---------------------------------------------------------------------------

def table_describe(table):
    """(table-describe table) -- a table with one row per numeric column:
    how many values are present, and their mean, standard deviation,
    minimum, 25th percentile, median, 75th percentile, and maximum. Missing
    values are skipped; columns of strings or dates are left out."""
    columns = table_columns(table, "table-describe")
    names, stats = [], []
    for n, v in columns:
        if v.items.dtype == object:
            continue
        values = floats_of(v, "table-describe")
        values = values[~np.isnan(values)]
        names.append(LispString(n))
        if len(values):
            q25, median, q75 = np.quantile(values, [0.25, 0.5, 0.75])
            stdev = values.std(ddof=1) if len(values) > 1 else np.nan
            stats.append([len(values), values.mean(), stdev, values.min(), q25, median, q75, values.max()])
        else:
            stats.append([0] + [np.nan] * 7)
    headings = ["count", "mean", "stdev", "min", "p25", "median", "p75", "max"]
    result = [("column", LispVector(names))]
    for j, heading in enumerate(headings):
        column = np.array([row[j] for row in stats], dtype=np.int64 if heading == "count" else np.float64)
        result.append((heading, to_vector(column)))
    return make_table_value(result)


SUMMARY_BUILTINS = {
    "table-group-by": table_group_by,
    "table-pivot": table_pivot,
    "table-join": table_join,
    "table-describe": table_describe,
}


# ---------------------------------------------------------------------------
# Drawdowns
# ---------------------------------------------------------------------------

def vector_drawdowns(dates, values, percent):
    """(vector-drawdowns dates values percent) -- each time the values fell
    more than `percent` percent below their previous high, as a table with
    a row per drop: the high (peak-date, peak), the date the drop first
    went past `percent` (below-date), the lowest point before the values
    got back to the high (trough-date, trough), how far that is below the
    high in percent (drop-pct), and the date they got back to the high
    (recovery-date, '() if they haven't yet). Missing values are skipped."""
    who = "vector-drawdowns"
    if not isinstance(dates, LispVector) or not isinstance(values, LispVector):
        raise LispError("%s: dates and values must be vectors" % who)
    if len(dates.items) != len(values.items):
        raise LispError("%s: dates has %d elements but values has %d"
                        % (who, len(dates.items), len(values.items)))
    if not is_number(percent) or percent <= 0:
        raise LispError("%s: percent must be a number above 0, such as 10, not %s" % (who, _brief(percent)))
    numbers = floats_of(values, who)

    drops = []          # one dict per drop
    current = None      # the drop under way, if the values are more than `percent` below the high
    peak_value, peak_date = None, None
    for date, value in zip(dates.items, numbers):
        value = float(value)
        if np.isnan(value):
            continue
        if value <= 0:
            raise LispError("%s: the values must be above 0, but one on %s is %s"
                            % (who, to_string(date), value))
        if peak_value is None or value >= peak_value:
            # A new high, or back to the old one: any drop under way is over.
            if current is not None:
                current["recovery-date"] = date
                current = None
            peak_value, peak_date = value, date
        elif current is not None:
            # Still in a drop: is this its lowest point so far?
            if value < current["trough"]:
                current["trough-date"], current["trough"] = date, value
        elif (1 - value / peak_value) * 100 > percent:
            # More than `percent` below the high: a new drop.
            current = {"peak-date": peak_date, "peak": peak_value, "below-date": date,
                       "trough-date": date, "trough": value, "recovery-date": None}
            drops.append(current)

    for drop in drops:
        drop["drop-pct"] = (1 - drop["trough"] / drop["peak"]) * 100
    headings = ["peak-date", "peak", "below-date", "trough-date", "trough", "drop-pct", "recovery-date"]
    return make_table_value([(h, column_vector([drop[h] for drop in drops])) for h in headings])


DRAWDOWN_BUILTINS = {
    "vector-drawdowns": vector_drawdowns,
}


BUILTINS = {}
BUILTINS.update(LOOKING_BUILTINS)
BUILTINS.update(ROW_VIEW_BUILTINS)
BUILTINS.update(COLUMN_BUILTINS)
BUILTINS.update(ROW_BUILTINS)
BUILTINS.update(SUMMARY_BUILTINS)
BUILTINS.update(DRAWDOWN_BUILTINS)


# ---------------------------------------------------------------------------
# A table shown a part at a time
# ---------------------------------------------------------------------------
# column-slider draws the rows of one value at a time. What draws them can ask for the whole table's column, so that
# something like a map's color scale is the same for every part.

_whole_tables = []


@contextlib.contextmanager
def drawing_part_of(table):
    """While this lasts, what is drawn is a part of the table."""
    _whole_tables.append(table)
    try:
        yield
    finally:
        _whole_tables.pop()


def whole_column_values(name):
    """The values of this column in the whole table that a part of is being drawn, or None if no part is being drawn
    or the table has no such column."""
    if not _whole_tables:
        return None
    columns = dict(table_columns(_whole_tables[-1], "column-slider"))
    return column_values(columns[name]) if name in columns else None
