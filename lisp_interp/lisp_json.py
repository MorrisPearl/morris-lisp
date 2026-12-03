"""JSON text, read as Lisp data and written from it: parse-json, json-text,
read-json-file, and write-json-file. (http-get-json, in lisp_http.py, reads
JSON from the web the same way.)

Reading: an object becomes a hash table with string keys (read it with
hash-table-ref), an array becomes a list, true/false become #t/#f, and null
becomes '().

Writing: a hash table becomes an object; a list or a vector, an array; a
string, a symbol or a keyword (without its colon), a string; a date, a
string such as "2026-12-03"; #t/#f, true/false; NaN and the infinities, null
(JSON has no numbers for them); a struct, an object of its slots; and a
table (a list of (name . vector) columns), an object with an array for each
column. '() is an empty array, so null written and read back comes back as
'(), and '() written comes back as '() too.
"""

import json
import math
import os

import numpy as np

from lisp_core import (
    Keyword, LispDate, LispError, LispHashTable, LispString, LispStruct, LispVector, NIL, Pair,
    _brief, pairs_to_list,
)
from lisp_http import json_to_lisp
from lisp_tables import is_table, table_columns


def lisp_to_json(value, who="json-text"):
    """Lisp data as the Python values json.dumps writes (see the module docstring)."""
    if isinstance(value, LispHashTable):
        return {json_key(key, who): lisp_to_json(v, who) for key, v in value.table.items()}
    if isinstance(value, LispStruct):
        return {str(slot): lisp_to_json(v, who) for slot, v in value.values.items()}
    if isinstance(value, Pair) and is_table(value):
        return {name: lisp_to_json(column, who) for name, column in table_columns(value, who)}
    if value is NIL or isinstance(value, Pair):
        return [lisp_to_json(v, who) for v in list_elements(value, who)]
    if isinstance(value, LispVector):
        return [lisp_to_json(v, who) for v in value.items.tolist()]
    if isinstance(value, Keyword):
        return str(value)[1:]
    if isinstance(value, str):          # a string or a symbol
        return str(value)
    if isinstance(value, LispDate):
        return value.date.isoformat()
    if isinstance(value, np.generic):
        return lisp_to_json(value.item(), who)
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (int, float)):
        return value
    raise LispError("%s: %s can't be written as JSON" % (who, _brief(value)))


def list_elements(value, who):
    """The elements of a proper list, or an error that says a pair such as (key . value) needs a hash table."""
    elements = []
    while isinstance(value, Pair):
        elements.append(value.car)
        value = value.cdr
    if value is not NIL:
        raise LispError("%s: a pair such as (key . value) can't be written as JSON -- for an object, use a hash table"
                        % who)
    return elements


def json_key(key, who):
    """An object's key: JSON's keys are all strings."""
    if isinstance(key, Keyword):
        return str(key)[1:]
    if isinstance(key, LispDate):
        return key.date.isoformat()
    if isinstance(key, (str, int, float)) and not isinstance(key, bool):
        return str(key)
    raise LispError("%s: the key %s can't be a JSON object's key" % (who, _brief(key)))


def indent_option(options, who):
    """The number of spaces from [:indent n] (#f, all on one line, if there is no :indent)."""
    options = list(options)
    if not options:
        return None
    if len(options) != 2 or str(options[0]) != ":indent":
        raise LispError("%s: the only option is :indent n" % who)
    return None if options[1] is False else int(options[1])


def parse_json(text):
    """(parse-json text) -- the JSON in the string text, as Lisp data: an object
    as a hash table with string keys, an array as a list, true/false as #t/#f,
    and null as '()."""
    if not isinstance(text, str):
        raise LispError("parse-json: expected a string of JSON, not %s" % _brief(text))
    try:
        return json_to_lisp(json.loads(str(text)))
    except json.JSONDecodeError as e:
        raise LispError("parse-json: not JSON: %s" % e)


def json_text(value, *options):
    """(json-text value [:indent n]) -- value written as JSON, a string: a hash
    table or struct as an object, a list or vector as an array, a table as an
    object of columns. With :indent n, each item goes on a line of its own,
    indented n spaces for each level."""
    return LispString(json.dumps(lisp_to_json(value), indent=indent_option(options, "json-text")))


def read_json_file(path):
    """(read-json-file path) -- the JSON in the file at path, as Lisp data (as parse-json gives it)."""
    with open(os.path.expanduser(str(path)), encoding="utf-8") as f:
        text = f.read()
    try:
        return json_to_lisp(json.loads(text))
    except json.JSONDecodeError as e:
        raise LispError("read-json-file: %s is not JSON: %s" % (path, e))


def write_json_file(path, value, *options):
    """(write-json-file path value [:indent n]) -- write value to the file at path
    as JSON (as json-text writes it; :indent 2 makes it easy to read), replacing
    what was there. Returns '()."""
    text = json.dumps(lisp_to_json(value, "write-json-file"), indent=indent_option(options, "write-json-file"))
    with open(os.path.expanduser(str(path)), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return NIL


BUILTINS = {
    "parse-json": parse_json,
    "json-text": json_text,
    "read-json-file": read_json_file,
    "write-json-file": write_json_file,
}
