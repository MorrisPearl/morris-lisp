# morris-lisp — The language

A Lisp for investment analysis: getting data (prices, option chains, and
accounts from Schwab and tastytrade; economic and financial data from FRED,
the SEC, the FDIC, the BLS, the BEA, the Census Bureau, Alpha Vantage, and Financial Modeling Prep;
any web API, CSV files, and SQLite), working with it as tables and vectors,
and modeling it: regression, simulated prices and portfolios, option
prices, the volatility smile, rates and mortgages, charts, and maps. It is
a whole Lisp too, with macros, structs, hash tables, error handling, and a
debugger, and it runs in a Jupyter notebook (usually), at a console, or on a
file. **Requires `numpy`**; everything else (ipykernel, matplotlib, pandas, the
tastytrade package) is needed only for the features that use it. The code
is meant to be read: "How the code is organized" says which file has what.

There are nine documents. **This one is the language**: its syntax, special
forms and macros, and the general builtins -- numbers, lists, strings, hash
tables, vectors and statistics, tables, dates, charts, input and output,
and the debugger. **The library manual,
[lisp_library_reference.md](lisp_library_reference.md)**, has the rest:
getting data, statistical models, dates and cash flows for finance, and
investments. Its first chapter, ["Where things are"](lisp_library_reference.md#where-things-are), is a map of them.
**The example programs,
[lisp_example_programs.md](lisp_example_programs.md)**, describes the programs in
`examples/` -- a chess player, a SQL interpreter, ELIZA, a Prolog, models of
mortgages, and a script for each part of the library -- and explains the
programming techniques they show. **Yield curves and simulated paths**, of interest rates
and of investment prices, are in [lisp_paths_manual.md](lisp_paths_manual.md); structured
deals in [lisp_cmo_manual.md](lisp_cmo_manual.md); regression in
[lisp_regression_manual.md](lisp_regression_manual.md); baseball, in
[lisp_baseball_manual.md](lisp_baseball_manual.md); forecasting questions in
[lisp_forecasting_manual.md](lisp_forecasting_manual.md); and which agency publishes what data, and
which function gets it, in [economic_data_guide.md](economic_data_guide.md).

This document aims to cover **every builtin and special form** of the
language: what its arguments mean, what it returns, and any non-obvious
behavior or error conditions. For a quicker orientation, read "Running
it", "Syntax", and "Special forms and standard macros" first, then treat
"Built-in functions" as a reference to search rather than read start to
end.

<!-- This list is made from the headings below: after adding or renaming a section, run
     python3 tools/make_contents.py -->
## Contents

- [Running it](#running-it)
- [Syntax](#syntax)
- [Special forms and standard macros](#special-forms-and-standard-macros)
  - [Defining variables and procedures](#defining-variables-and-procedures)
    - [define](#define)
    - [defun](#defun)
    - [defvar, defparameter](#defvar-defparameter)
    - [set!](#set)
    - [setq](#setq)
    - [setf](#setf)
    - [push, pop, incf, decf](#push-pop-incf-decf)
    - [lambda](#lambda)
    - [begin](#begin)
    - [progn](#progn)
    - [prog1](#prog1)
    - [lazy-load](#lazy-load)
  - [Variadic parameters](#variadic-parameters)
  - [Optional arguments](#optional-arguments)
  - [Keyword arguments](#keyword-arguments)
  - [Local variables](#local-variables)
    - [let](#let)
    - [named let](#named-let)
    - [let*](#let-1)
    - [flet, labels](#flet-labels)
    - [values, multiple-value-bind](#values-multiple-value-bind)
    - [destructuring-bind](#destructuring-bind)
    - [with-columns](#with-columns)
  - [Choosing](#choosing)
    - [if](#if)
    - [cond](#cond)
    - [case](#case)
    - [ecase](#ecase)
    - [typecase, etypecase](#typecase-etypecase)
    - [when, unless](#when-unless)
    - [and](#and)
    - [or](#or)
  - [Looping](#looping)
    - [dolist](#dolist)
    - [dotimes](#dotimes)
    - [while](#while)
    - [do](#do)
    - [loop](#loop)
  - [Leaving early](#leaving-early)
    - [block, return-from](#block-return-from)
  - [Generators](#generators)
    - [define-generator](#define-generator)
    - [generator](#generator)
    - [yield](#yield)
    - [yield-from](#yield-from)
    - [generator-next, generator-done?](#generator-next-generator-done)
    - [generator->list](#generator-list)
    - [generator?](#generator-1)
    - [generator-close!](#generator-close)
    - [permutations](#permutations)
  - [Structs](#structs)
    - [defstruct](#defstruct)
    - [with-struct](#with-struct)
  - [Errors and cleanup](#errors-and-cleanup)
    - [catch-error](#catch-error)
    - [ignore-errors](#ignore-errors)
    - [handler-case](#handler-case)
    - [unwind-protect](#unwind-protect)
    - [catch throw](#catch-throw)
    - [assert](#assert)
    - [with-sqlite](#with-sqlite)
  - [Quoting](#quoting)
    - [quote](#quote)
    - [quasiquote](#quasiquote)
  - [Macros](#macros)
    - [defmacro](#defmacro)
  - [Debugging](#debugging)
    - [breakpoint](#breakpoint)
    - [backtrace](#backtrace)
    - [pretty-print-function, pretty-print-macro](#pretty-print-function-pretty-print-macro)
- [Built-in functions](#built-in-functions)
  - [Arithmetic](#arithmetic)
  - [Random numbers](#random-numbers)
  - [Comparison / equality / booleans](#comparison--equality--booleans)
  - [Pairs and lists](#pairs-and-lists)
  - [Hash tables](#hash-tables)
  - [Strings](#strings)
  - [Regular expressions](#regular-expressions)
  - [Formatting numbers and text](#formatting-numbers-and-text)
  - [Vectors](#vectors)
  - [Vector math and statistics](#vector-math-and-statistics)
  - [Matrices](#matrices)
  - [Tables](#tables)
  - [Structs](#structs-1)
  - [Dates](#dates)
  - [The clock](#the-clock)
  - [Charting](#charting)
  - [Displaying tables](#displaying-tables)
  - [Widgets in a notebook](#widgets-in-a-notebook)
  - [Input / output](#input--output)
  - [Saving variables](#saving-variables)
  - [Metaprogramming](#metaprogramming)
  - [Help](#help)
  - [Introspection / debugging](#introspection--debugging)
  - [Debugging](#debugging-1)
  - [Verbose mode and stack traces](#verbose-mode-and-stack-traces)
  - [Profiling](#profiling)
  - [Test coverage](#test-coverage)
- [A short example](#a-short-example)
- [How the code is organized](#how-the-code-is-organized)
- [Running the tests](#running-the-tests)
- [Adding your own builtins](#adding-your-own-builtins)
  - [What a builtin receives and returns](#what-a-builtin-receives-and-returns)

## Running it

- **In a Jupyter notebook** -- the usual way. Run `python3
  install_lisp_kernel.py` once, then choose "morris_lisp" in Jupyter's
  kernel picker. Every cell is Lisp. One environment lasts as long as the
  kernel (Kernel > Restart starts a new one).
  - **What a cell shows.** Its last value, as the console prints it. A
    table is shown as a table, as `display-table` shows it (its first 20
    rows, and how many there are), and a long list or vector, or a big hash
    table, shows only its first 100 elements or entries, and how many more it
    has -- `(print x)` shows all of it, and `(display-table t :max-rows #f)`
    every row. A value that holds itself (a hash table that is one of its own
    values, say) can't be printed: the cell says so, as an error. Charts are drawn in the
    cell, and `display-table`, `display-markdown`, `display-html`, and
    `display-svg` show what they're given. `_`, `__`, and `___` are the
    last three values, and `_5` the value of cell 5.
  - **Errors.** An error shows the chain of Lisp calls that led to it, then
    the message (see "Errors", below). The whole cell is read before any of
    it runs, so a cell with a missing parenthesis does nothing at all, and
    the message says on which line the unclosed `(` is.
  - **Stopping.** Kernel > Interrupt stops the cell, and shows the Lisp
    calls that were running when it stopped -- which is also a quick way to
    see where a slow program spends its time. `(abort)` stops it from inside
    the program.
  - **Help.** **Tab** completes a name, and **Shift-Tab** shows the help of
    the name at the cursor, as `(help name)` does (see "Help", below).
  - **The debugger.** A `(breakpoint)`, a `(break f)`, or an error with
    `break-on-error` opens a debug REPL in the running cell's output, made
    with `ipywidgets` (see "Debugging", below). `(read-line)` asks the
    notebook for a line, as `input()` does in a Python notebook.
  - It needs `ipykernel`, and `matplotlib` for charts; `ipywidgets` and
    `ipydatagrid` for widgets (see "Widgets in a notebook").
- **At the console** -- `python3 lisp_interpreter.py`, with no arguments (or
  `-`). A form is run once its parentheses balance, so a definition can
  take several lines, and its value is shown as a notebook cell's is.
  Control-C stops what is running, and shows where it was.
- **A file** -- `python3 lisp_interpreter.py script.lsp` runs that file.
  `save-chart` saves a chart, as long as matplotlib is installed.
  - **Words after the file name** -- `python3 lisp_interpreter.py script.lsp
    KO 6` gives the script the words `"KO"` and `"6"`: `(command-line-arguments)`
    returns `("KO" "6")`. `destructuring-bind` can name them, with defaults
    for any left off: `(destructuring-bind (&optional (symbol "BRK/B"))
    (command-line-arguments) ...)`, as `examples/option_methods_example.lsp`
    does. They're strings; `string->number` makes a number of one.
- **From another Python program** -- import `lisp_runner.py`, and call
  `run_file` with the name of a `.lsp` file; it runs the file in a new
  environment (a notebook's: the builtins, the libraries, and the init file)
  and returns the value of its last form:

  ```python
  import sys
  sys.path.insert(0, "/path/to/morris_lisp/lisp_interp")   # the folder lisp_runner.py is in
  import lisp_runner

  value = lisp_runner.run_file("model.lsp")                # the value of the file's last form
  lisp_runner.run_file("prices.lsp", arguments=["KO", "6"])    # its (command-line-arguments) is ("KO" "6")

  env = lisp_runner.new_environment()                      # one environment for several things in turn
  lisp_runner.run_file("setup.lsp", env)
  lisp_runner.run_text("(+ 1 2)", env)                     # 3
  ```

  What the program displays goes to standard output, unless
  `new_environment(output=texts.append)` collects it. A Lisp error raises
  `lisp_core.LispError`; `lisp_core.format_error_report(error)` is the report
  the console prints. A value comes back as the interpreter holds it -- a list
  is a `lisp_core.Pair`, a vector a `lisp_core.LispVector` (its `.items` a
  numpy array) -- and `lisp_core.to_string(value)` is the text the console
  would show. `lisp_runner.repl(env)` opens the console.
- **Verbose flags** -- `-v`, `-vv`, `-vvv` (levels 1-3), `--verbose` (level 1),
  or `--verbose=N` (N = 0-3) may come before the script name: `python3
  lisp_interpreter.py -vv script.lsp` traces every procedure call as the
  script runs -- see "Verbose mode and stack traces", below. The
  `LISP_VERBOSE` environment variable (0-3) does the same.
- **Errors** -- a script that has an error stops with exit status 1 and
  prints, to stderr, the chain of procedure calls that led to it followed by
  the message (`Lisp traceback (most recent call last): ...` /
  `Error: ...`) -- the same report the console and Jupyter show.
  The message starts with the name of the procedure, builtin, or special
  form that went wrong: `cons: expected 2 arguments, got 1`,
  `sqrt: expected a nonnegative input, got -1.0`,
  `define: badly formed: (define x)`. (A builtin is written in Python, and
  when Python itself objects to what it was given, the interpreter turns
  Python's message into one of these.) A name that isn't defined says which
  defined names are spelled nearly the same: `unbound symbol: tabel-head --
  did you mean table-head?`. Set `LISP_PYTHON_TRACEBACK=1` to get Python's
  own traceback of the interpreter's internals as well, including the
  Python exception behind a builtin's error.

Every fresh environment -- a notebook's, the console's, and a script's --
loads these Lisp files before doing anything else:

1. `macros_init.lsp` and `loop.lsp`, the standard macros, such as `let`,
   `dolist`, `while`, `case`, and `loop` (see "Special forms and standard
   macros", below). They're part of the interpreter: `make_global_env()`
   loads them into every new environment.
2. `lib/autoloads.lsp`, which makes the libraries' functions callable
   without loading the libraries first (see `lazy-load`).
3. `init.lsp` (next to `lisp_interpreter.py`; override with the
   `LISP_INIT_FILE` environment variable), if it exists. It's entirely
   optional -- a missing init file is silently skipped. Put your own
   always-available definitions/macros there instead of `(load ...)`-ing
   them by hand in every notebook.

**Where `load` finds a file** -- `(load "name.lsp")` looks in the current
directory, then in each directory listed in the `LISP_PATH` environment
variable (separated by colons, as in `PATH`), then in the interpreter's own
`lib` and `examples` directories. So `(load "solver.lsp")` works from a
notebook in any directory, and so does a library that loads another. To use
your own directories, set `LISP_PATH` before starting Jupyter or the
interpreter, e.g. `export LISP_PATH=~/models:~/models/common`.

## Syntax

| Type | Example | Notes |
|---|---|---|
| Integer | `42`, `-7` | Python `int` |
| Float | `3.14`, `-0.5`, `nan`, `inf` | Python `float`. `nan` ("not a number", the missing-value marker) and `inf` (infinity) are numbers too, so they can't be used as names (see below) |
| String | `"hello"` | Double-quoted; `\n`, `\t`, `\r`, `\f` (a form feed, the page break of a printer), `\"`, `\\` escapes. A backslash before any other character is kept, as in Python, so a regular expression can be written as it is: `"\d+"`. A string may instead be written between vertical bars, `|say "hi"|`, which is easier to read when it has many quotation marks in it: it has the same escapes, with `\|` for a bar inside it The REPL prints a string the same way, in quotes and with `\"` and `\\` for a quote mark or backslash inside it, so what it prints can be typed back in (see `display`) |
| Boolean | `#t`, `#f` | Everything except `#f` counts as true. `t` is `#t` too (see "If you know Common Lisp", below) |
| Symbol | `foo`, `list->vector` | Identifiers: anything that isn't read as a number or one of the types above |
| quote | `'(a b c)` , `'(1 2 3)` , `'f`| Something that is not to be evaluated, but is treated as data |
| Keyword | `:name`, `:x` | A `Symbol` subtype, but SELF-EVALUATING (never needs `quote`) — used at call sites for keyword arguments; see "Keyword arguments", below |
| Pair / list | `(1 2 3)`, `'(a b c)` | Built from cons cells; `()` is the empty list |
| Dotted pair | `(1 . 2)`, `(a b . c)` | An IMPROPER list — `.` before the last element sets the final cdr directly instead of `()`. Mainly used for variadic parameter lists (see below), but works anywhere |
| Quasiquote | `` `(a ,b ,@c) `` | Like `quote`, but `,x` splices in the value of `x` and `,@x` splices in the elements of list `x` — see Macros below |
| Vector | `#(1 2 3)`, `(vector 1 2 3)` | Fixed-size; holds numbers, strings, and/or dates (not lists or booleans) |
| Date | `(date 2024 3 15)`, `2024-03-15` | Prints as `2024-03-15`, and a word written that way is read as that date (see "Words that are dates", below) |
| Struct | `#S(point :x 1 :y 2)`, `(make-point :x 1 :y 2)` | A record of a type made by `defstruct`: prints as `#S(...)`, and reads back as that struct (see `defstruct`) |
| Hash table | `#H(("a" . 1) ("b" . 2))`, `(make-hash-table)` | Prints as `#H(...)`, with every key and value, and reads back as a hash table with those entries (see "Hash tables") |
| Function | `#.(lambda (x) (* x 2))`, `#.car` | Prints as `#.` and its code, or for a builtin `#.` and its name, and reads back as a function (see "Functions print as their code", below) |
| Model | *(returned by regression)* | Prints as `#<linear-model ...>` etc. |

**Words that are numbers.** The reader reads a token as a number if
Python can read it as one, and that includes `nan`, `inf`, and
`infinity`, in any mix of upper and lower case (`NaN`, `Inf`, `Infinity`),
with or without a `+` or `-` in front. (Also `1_000`, which is `1000`.) So
none of these can be the name of a variable, parameter, or function.
Trying to use one as a name is an error, rather than something that
silently does nothing:

```lisp
(define nan 5)       ; an error: nan can't be used as a name -- a name must be a symbol
(let ((inf 1)) inf)  ; an error too, the same one
```

**Words that are dates.** A word written year-month-day, such as `2026-11-20`, is read as that date: it is how a date prints, so a
date that is printed (or written to a file, with `write-to-string`) reads back as a date, not as a symbol. A word written that way that
is no date is an error, so such a word cannot be a name either.

```lisp
(date? 2026-11-20)                                   ; => #t
(date-month 2026-11-20)                              ; => 11
(equal? (date 2026 11 20) (read-from-string "2026-11-20"))   ; => #t
(read-from-string "2026-02-30")                      ; an error: 2026-02-30 is written as a date, year-month-day, but there is no such date
```

**Functions print as their code.** A function prints as `#.` and its code, `#.(lambda (x) (* x 2))`, rebuilt from what it was made
of, as `pretty-print` shows it (so without its comments); and a builtin, a generic function, a struct's constructor, and the stand-in
that `lazy-load` makes for a library's function, as `#.` and a name, `#.car`. Either reads back as a function: `#.(lambda ...)` as the
function that the lambda expression makes at the top level, and `#.car` as the function called `car` there. (In Common Lisp, `#.`
evaluates what follows it as it is read; here it may only be followed by a lambda expression or a name, so reading runs nothing.) A
function made at the top level reads back as one that does what it did. One made inside another function, or a `let`, that uses its
variables (a *closure*) does not: what is written is its code, and not the values of those variables, so the function made from the
code looks them up at the top level instead. `closure-variables` says which they are.

```lisp
(define (area w h) (* w h))
area                                                 ; => #.(lambda (w h) (* w h))
((read-from-string (write-to-string area)) 3 4)      ; => 12
(list car +)                                         ; => (#.car #.+)
(define (constant rate) (lambda (index) rate))
(constant 0.06)                                      ; => #.(lambda (index) rate)
(closure-variables (constant 0.06))                  ; => (rate)
```

What is not data at all, such as a widget, a database connection or a struct's type, prints as `#<...>`, which says what it is but not
how to make it again: reading `#<` is an error.

**Comments** run from `;` to the end of the line, or from `#|` to `|#`, over any number of lines. One `#| ... |#` can be inside
another, so you can turn off a piece of a program that has such comments in it.

```lisp
(+ 1 2)          ; => 3    everything after the semicolon is a comment
#| This is a comment
   of two lines. |#
(* 2 #| and this is one in the middle of a line |# 21)    ; => 42
```

**If you know Common Lisp**, most of what you are used to is here (`defun`, `defmacro`, `defstruct`, `loop`, `setf`, `handler-case`,
and so on), and these are the differences to know about first:

- **`t`** is a variable whose value is `#t`, so `(cond (test ...) (t ...))` works, and `t` can also be the last clause of a `case`. You
  can still use `t` as a name of your own, for a time or a table, say. A quoted `'t` is just the symbol `t`.
- **`nil`** isn't defined, and using it is an error that says what to write instead. In Common Lisp, `nil` is both false and the empty
  list. Here those are two different things, `#f` and `'()`, and `'()` counts as **true**: test for an empty list with `(null? x)`.
- **`#'car`** is the same as `car`. A function and a variable can't have the same name, so nothing needs to say which one is meant,
  and `(f x)` calls the function in the variable `f`, where Common Lisp needs `(funcall f x)`. (`funcall` works too.)

```lisp
(cond ((> 1 2) 'greater) (t 'not-greater))    ; => not-greater
(mapcar #'abs '(-1 2 -3))                     ; => (1 2 3)
(if '() 'true 'false)                         ; => true
(if nil 1 2)
; an error: unbound symbol: nil -- write #f for false, or '() for the empty list.
```

## Special forms and standard macros

These are the forms that aren't ordinary procedure calls: `define`, `if`,
`let`, loops, error handling, and so on. Some are **special forms**, built
into the evaluator (`lisp_core.py`); the rest are **standard macros**,
written in Lisp in `macros_init.lsp` and `loop.lsp`, which every new
environment loads at startup (see "Running it", above). You use both the
same way, so they're described together here, grouped by what they're for.
For the curious, the macros are `let`, `let*`, `destructuring-bind`,
`lazy-load`, `dolist`, `while`, `do`, `loop`, `return`, `define-generator`, `generator`, `yield-from`, `when`, `unless`, `case`,
`setf`, `setq`, `progn`, `assert`, `with-sqlite`, `with-columns`, `pretty-print-function`, and
`pretty-print-macro`; everything else here is a special form.

What they have in common: a form receives its argument *expressions*
unevaluated, and decides what to evaluate and when — which is what
distinguishes it from an ordinary procedure call, where every argument is
evaluated before the call happens. A special form works on the expressions
directly; a macro rewrites them into other code (`let` into a call of a
`lambda`, `while` into a local function that calls itself), which is then
evaluated in its place. To see what a macro call becomes, use
`macroexpand-1`, e.g. `(macroexpand-1 '(while (< i 3) (set! i (+ i 1))))`.
The top of `macros_init.lsp` explains how its macros are written, as a
tutorial for writing your own (see also "Macros", below); `loop.lsp` is a
larger example, a macro that reads a small language of its own.

A form that isn't written correctly, such as `(define x)`, is an error that
says so: `define: badly formed: (define x)`.

**Tail calls.** A procedure call that's the last thing a body does — in
tail position, including through `if`, `cond`, `when`, `unless`, `case`,
`let`, `let*`, `begin`, `and`, and `or` — doesn't grow the
stack, so a loop written as a function that calls itself can run any
number of times. (A call inside a `block` does take a little memory until
the block finishes, and so does one in a function that uses `return-from`,
in a loop, or in a `catch-error`, `catch`, or `unwind-protect`.)

### Defining variables and procedures

`define` gives a name a value, or defines a procedure; `set!` changes a
variable's value; `lambda` makes a procedure without a name; `begin` runs
several expressions where one is expected. What a parameter list can say
is in "Variadic parameters" and "Keyword arguments", next.

#### define
#### `(define name expr)` / `(define (name params...) body...)`
First form: evaluates `expr` and binds it to `name` in the current
environment (creating the binding if it doesn't already exist there).
Second form (function-definition sugar): defines `name` as a function with
the given parameter list and body, without evaluating anything at
definition time — equivalent to `(define name (lambda (params...)
body...))`. `params` may be a fixed list `(a b)`, a dotted/variadic list
`(a b . rest)`, or (using dotted-pair syntax directly in the target)
`(name . args)` for a fully-variadic function — see "Variadic parameters",
below. Returns `name`.

```lisp
(define x 10)                  ; => x
(define (square n) (* n n))    ; => square
(square 5)                     ; => 25
```

**Names that are taken.** Two kinds of name are already in use:

- **A special form's name can't be a variable's** — `if`, `quote`,
  `define`, `set!`, `lambda`, `begin`, `cond`, `and`, `or`, and the others
  of this chapter that the evaluator itself carries out. `(if a b c)` is
  always the special form, whatever a variable called `if` held, so such a
  variable could only confuse. It is an error in `define`, in `set!`, as a
  parameter, and in `let`:

  ```lisp
  (let ((if 3)) if)
  ; an error: if can't be used as a name -- it is a special form, a part of the language itself
  ```

- **Giving a built-in function's name a new value, at the top level, gets
  a warning.** The standard macros and the libraries are written in Lisp,
  and call the built-in functions by name: after `(define car 5)`, `let*`
  stops with "not a procedure: 5". So `(define count 0)` goes ahead, but
  says `Warning: define: count is a built-in function, and this gives the
  name a new value...`, once (after that, the name is no longer a built-in
  function's). `set!` and `defmacro` warn the same way. It is a warning and
  not an error because replacing a function is sometimes what you want: a
  test, say, that puts a stand-in in place of a function that downloads.
  A parameter or a local variable with a built-in function's name, such as
  `list` or `count`, hides the function only inside its own procedure, and
  gets no warning. (Macros used there that call the function would still
  get the variable, so another name is safer.) The functions that
  libraries define in Lisp can be defined again without a warning.

#### defun
#### `(defun name (params...) body...)`
Common Lisp's way to write `(define (name params...) body...)`: the same
parameters (`&optional`, `&key`, `&rest`), and a string first in the body is
the function's documentation. Returns `name`.

```lisp
(defun cube (n) "n times n times n" (* n n n))    ; => cube
(cube 3)                                         ; => 27
```

#### defvar, defparameter
#### `(defvar name [value [documentation]])`, `(defparameter name value [documentation])`
Make `name` a **special variable**: a setting that `let` can change for a
while, for everything that runs inside the `let` -- the functions it calls,
too -- and that goes back to what it was when the `let` ends, however it
ends (normally, with an error, or with a `throw`). By custom the name
begins and ends with `*`. An ordinary variable doesn't work this way: a
`let` of it makes a new variable that only the code written inside the
`let` sees, and a function defined elsewhere still sees the global one.

`defvar` sets the value only if `name` has none yet, so loading a file a
second time keeps a value you have set since; `defparameter` always sets it.
Both return `name`.

```lisp
(defvar *discount-rate* 0.05)
(define (present-value-of amount) (/ amount (+ 1 *discount-rate*)))
(present-value-of 105)                                  ; => 100.0
(let ((*discount-rate* 0.25)) (present-value-of 125))   ; => 100.0 -- the function sees the let's value
*discount-rate*                                         ; => 0.05 -- and the let is over
(defvar *discount-rate* 0.07)                           ; already has a value, so it keeps 0.05
*discount-rate*                                         ; => 0.05
(defparameter *discount-rate* 0.07)
*discount-rate*                                         ; => 0.07
(special-variable? '*discount-rate*)                    ; => #t
```

Two things to know. A `let` decides whether a name is special when it is
first run, so put the `defvar` before the functions whose `let`s bind the
name. And a function's parameter with a special variable's name is an
ordinary parameter, seen only inside that function. (The `let` sets the
global value and puts the old one back with `unwind-protect`, so, like
`unwind-protect`, a function that calls itself inside such a `let` can go
only about 250 deep.)

#### set!
#### `(set! name expr)`
Evaluates `expr` and rebinds the *existing* binding of `name`, found by
walking outward through enclosing environments. Raises `LispError: unbound
symbol: ...` if `name` isn't bound anywhere in that chain — unlike
`define`, `set!` can never create a new binding, only change one that
already exists. It returns `'()`.

```lisp
(define x 10)
(set! x 20)
x                               ; => 20
(set! brand-new 5)
; an error: unbound symbol: brand-new -- set!, setf, and setq change a variable that exists already; (define brand-new ...) makes a new one
```

#### setq
#### `(setq variable value ...)`
Common Lisp's older way to change variables: `(setq a 1 b 2)` sets `a`, then
`b`, and returns the last value. Each variable must exist already, as for
`set!`.

```lisp
(define a 0)
(define b 0)
(setq a 10 b (+ a 1))           ; => 11
(list a b)                      ; => (10 11)
```

#### setf
#### `(setf place value)`
Puts `value` in a **place**, and returns it, as Common Lisp's `setf` does.
A place is a variable, or what one of these reads: `car`, `cdr`, `first`,
`rest`, `nth`, `list-ref`, `vector-ref`, `hash-table-ref`, `struct-ref`,
or a struct's accessor, such as `(point-x p)`. (A struct's accessor works
because `defstruct` makes a setter for it, `point-x-set!`: `(setf (f
arg...) value)` is `(f-set! arg... value)` for any `f` that has one.) The
parts of a place, such as the `v` and `i` of `(vector-ref v i)`, are each
evaluated once.

```lisp
(define v (vector 1 2 3))
(setf (vector-ref v 0) 9)       ; => 9
v                               ; => #(9 2 3)
(define items (list 'a 'b 'c))
(setf (nth 1 items) 'x)         ; => x
items                           ; => (a x c)
(define table (make-hash-table))
(setf (hash-table-ref table 'rate) 0.05)   ; => 0.05
(defstruct point x y)
(define p (make-point :x 1 :y 2))
(setf (point-x p) 5)            ; => 5
p                               ; => #S(point :x 5 :y 2)
```

#### push, pop, incf, decf
#### `(push item place)`, `(pop place)`, `(incf place [n])`, `(decf place [n])`
Standard macros for changing a variable or any other place that `setf`
can set, as in Common Lisp. `push` puts `item` on the front of the list in
the place, and returns the new list; `pop` takes the first element off,
and returns it. `incf` adds `n` (1 unless given) to the number in the
place, `decf` takes it away, and each returns the new value.

```lisp
(define stack '())
(push 1 stack)                  ; => (1)
(push 2 stack)                  ; => (2 1)
(pop stack)                     ; => 2
stack                           ; => (1)
(define n 10)
(incf n)                        ; => 11
(decf n 5)                      ; => 6
(define counts (vector 0 0 0))
(incf (vector-ref counts 1))    ; => 1
(incf (vector-ref counts 1) 5)  ; => 6
```

#### lambda
#### `(lambda params body...)`
Creates and returns an anonymous procedure, closing over the environment
active where the `lambda` appears. `params` follows the same three shapes
`define`'s function form does (fixed, dotted, or a bare symbol collecting
every argument).

```lisp
((lambda (x y) (+ x y)) 3 4)   ; => 7
(define add1 (lambda (n) (+ n 1)))
(add1 41)                      ; => 42
```

#### begin
#### `(begin expr...)`
Evaluates each expression in order, returning the value of the last one (or
`'()` if there are none). The last expression is in tail position.

```lisp
(begin (display "a") (display "b") 42)   ; prints ab, => 42
```

#### progn
#### `(progn form...)`
Common Lisp's name for `begin`.

```lisp
(progn (display "a") (display "b") 42)   ; prints ab, => 42
```

#### prog1
#### `(prog1 first-form form...)`
Evaluates every form, in order, and returns the **first** one's value: for
taking a value and then changing what it came from.

```lisp
(define waiting '(a b c))
(prog1 (car waiting) (set! waiting (cdr waiting)))   ; => a
waiting                                              ; => (b c)
```

#### lazy-load
#### `(lazy-load file name...)`
A macro that makes each `name` a function that, the first time it's
called, loads `file` (as `load` does) and then calls the function of that
name the file defined, with the same arguments. So a library's functions
can be called without loading it first, and the file isn't read until one
of them is. (Emacs Lisp calls this `autoload`.) It returns the names.

```lisp
(lazy-load "solver.lsp" ridders nelder-mead)
(ridders (lambda (x) (- (* x x) 2)) 0 2)    ; loads solver.lsp, then calls its ridders
```

Each name is first a stand-in, a *stub*, which the file's own definition
replaces when it's loaded: the stubs of all the names at once, since the
file defines them all, so the file is loaded once -- even when one stub is
called while the arguments of another are worked out, as in `(show-things
(make-things))` the first time either is used: the stub that finds the file
loaded already just calls the function there. A stub that the file doesn't
replace is an error (`lazy-load: solver.lsp didn't define ...`), not a
loop. It works for functions, not for a file's macros or variables:
a macro is needed before the code that uses it runs, and a variable isn't
called. `lib/autoloads.lsp` has the lazy-loads for the libraries that come
with the interpreter, and every notebook, console, and script loads it
before the init file, so that `(option-methods creds "KO")` works without
a `load`. `macros_init.lsp` shows what a stub
looks like.

### Variadic parameters

A `lambda`/`define`/`defmacro` parameter list can take these shapes:

| Form | Example | Meaning |
|---|---|---|
| Proper list | `(a b c)` | Fixed arity — exactly 3 arguments, as always |
| Dotted list | `(a b . rest)` | `a` and `b` are fixed; `rest` collects every additional argument into a list (possibly empty) |
| Bare symbol | `args` (no parens at all) | Every argument, with no fixed ones, collected into `args` |
| `&rest` | `(a b &rest rest)` | The same as the dotted list, written as Common Lisp does (`&body` is the same) |
| `&optional` | `(a &optional b (c 10))` | `a` is required; `b` and `c` may be left off, and are then `'()` and `10` |

```lisp
(define (f a b . rest) (list a b rest))
(f 1 2 3 4 5)                  ; => (1 2 (3 4 5))

(define sum-all (lambda nums (apply + nums)))
(sum-all 1 2 3 4)              ; => 10
```

### Optional arguments

After the required parameters, `&optional` starts parameters that may be left off: each is a bare symbol (default `'()`) or
`(name default-expr)`. They take the arguments after the required ones, in order, and a parameter with no argument gets its
default, evaluated in a scope where the parameters before it are already bound. A rest parameter (`&rest`, or a dot) or `&key` can
follow them, but not both:

```lisp
(define (f a &optional (b (* a 2)) c) (list a b c))
(f 1)                           ; => (1 2 ())
(f 1 5)                         ; => (1 5 ())
(f 1 5 6)                       ; => (1 5 6)

(define (g a &optional (b 10) &rest more) (list a b more))
(g 1 2 3 4)                     ; => (1 2 (3 4))
```

Calling with too many arguments is an error that says how many are allowed (`expected 1 to 3 arguments, got 4`). With `&key` after
`&optional`, the optional parameters take the first arguments, so a keyword is taken for an optional one if they are not all given:
write the optional arguments, or use `&key` alone.

This works identically for `defmacro` — a macro can take a variable number
of arguments the same way a function can. Calling a fixed-arity function or
macro with the wrong number of arguments raises `LispError: expected N
argument(s), got M`; a variadic one raises `LispError: expected at least N
argument(s), got M` if you supply fewer than its fixed parameters require.

### Keyword arguments

A fourth parameter-list shape, mutually exclusive with the dotted/bare-symbol
rest-parameter forms above: fixed positional parameters followed by `&key`
and a list of keyword-parameter specs, each a bare symbol (default `'()`) or
`(name default-expr)`:

```lisp
(define (f a &key (b 10) c) (list a b c))
(f 1)                           ; => (1 10 ())
(f 1 :c 30)                     ; => (1 10 30)
(f 1 :c 30 :b 20)               ; => (1 20 30)   -- any order, each optional
```

At the call site, every argument after the fixed positional ones must come
in `:keyword value` pairs (in any order); an unrecognized keyword, or a
missing value for the last one, raises a `LispError`. `default-expr` is
evaluated once per call, if that keyword wasn't supplied, in an environment
where earlier parameters and keyword slots are already bound — so a later
default can refer to an earlier one, same as Common Lisp.

A keyword like `:b` is its own self-evaluating datatype (`Keyword`, a
`Symbol` subtype — see the Syntax table above), so it's never quoted.
`keyword?` tells them apart from ordinary symbols (`symbol?` is still true
for a keyword too, same as Common Lisp).

`&key` works identically for `defmacro`: a keyword parameter is bound to
the call site's raw, unevaluated argument expression (or, if omitted, the
raw `default-expr` itself, also unevaluated) — consistent with how every
other macro parameter is bound (see "Macros", below).

`defstruct`'s generated `make-<name>` constructor (below) is built entirely
out of this feature — struct construction is just an ordinary `&key`
procedure, not a separate mechanism.

### Local variables

`let` and `let*` give names to values for the length of a body — the
names exist only inside it. `destructuring-bind` names the parts of a
list.

#### let
#### `(let ((name val)...) body...)`
A macro that expands to `((lambda (name...) body...) val...)`: every `val`
is evaluated in the *outer* environment (none of them can see each other's
bindings), then `body...` runs with all the names bound simultaneously.
(The expansion uses `%scope-lambda`, a `lambda` that stack traces leave
out, since a `let` isn't a function call.) Each binding must be
`(name val)`; anything else is an error.

```lisp
(let ((a 1) (b 2)) (+ a b))    ; => 3
```

A name made special by `defvar` or `defparameter` is bound differently:
for as long as the body runs, everything sees the new value, not only the
body itself (see "defvar, defparameter", above).

#### named let
#### `(let name ((var val)...) body...)`
A loop, or any recursion, without a separate `define`. It makes a procedure
called `name` whose parameters are the variables, calls it with the values
(evaluated outside, where `name` doesn't exist yet), and returns what it
returns. Inside `body...`, `(name new-val...)` goes around again with the
variables given new values. A call in tail position (the last thing the
body does) is a loop: it doesn't use more of the stack however many times
it goes around. `name` exists only inside the form.

```lisp
(let count ((i 0) (total 0))
  (if (< i 5)
      (count (+ i 1) (+ total i))        ; around again
      total))                            ; => 10

(let fact ((n 5))                        ; not in tail position: recursion
  (if (= n 0) 1 (* n (fact (- n 1)))))   ; => 120
```

#### let*
#### `(let* ((name val)...) body...)`
Like `let`, but a macro that expands to nested single-binding `let`s, so
each `val` expression can see every `let*` binding that came before it in
the same form.

```lisp
(let* ((a 1) (b (+ a 1))) (list a b))   ; => (1 2) -- b's val sees a
```

#### flet, labels
#### `(flet ((name (params...) body...)...) body...)`, `(labels ((name (params...) body...)...) body...)`
Functions that only the body can call. `labels`' functions can call
themselves and each other; `flet`'s can't -- inside one, a name means what
it means outside the `flet`, so an `flet` function can stand in for a
function of the same name and still call it. (A `define` inside a function
body makes a local function too, as `labels` does.)

```lisp
(labels ((even-depth? (n) (if (= n 0) #t (odd-depth? (- n 1))))
         (odd-depth? (n) (if (= n 0) #f (even-depth? (- n 1)))))
  (even-depth? 10))                                  ; => #t

(define (twice x) (* 2 x))
(flet ((twice (x) (+ 1 (twice x))))                  ; the twice inside is the one outside
  (twice 5))                                         ; => 11
```

#### values, multiple-value-bind
#### `(values value...)`, `(multiple-value-bind (name...) expression body...)`, `(multiple-value-list expression)`
A function that gives back more than one thing, such as a bond's price and
its duration, ends with `(values price duration)`, and the caller takes
them apart with `multiple-value-bind`, which binds each name to one of the
values and runs the body. Names past the last value get `'()`, and values
past the last name are ignored.

In this Lisp, unlike Common Lisp, the values are simply a list: `(values 1
2)` is `(1 2)`, and a caller that doesn't take them apart gets the whole
list, not just the first. A value that isn't a list counts as one value.
`multiple-value-list` gives the list.

```lisp
(define (price-and-duration yield) (values (* 100 (- 1 yield)) 4.5))
(multiple-value-bind (price duration) (price-and-duration 0.05)
  (list price duration))                             ; => (95.0 4.5)
(multiple-value-bind (a b) 7 (list a b))             ; => (7 ())
(multiple-value-list (values 1 2))                   ; => (1 2)
```

#### destructuring-bind
#### `(destructuring-bind pattern expression body...)`
Evaluates `expression`, which gives a list, binds the variables in
`pattern` to its parts, and runs `body...` with them, as Common Lisp's
`destructuring-bind` does. The pattern has the shape of the list, and can
have, in this order:

| Part | What it binds |
|---|---|
| variables | one for each element, or a pattern of its own for an element that is a list: `(a (b c) d)` |
| `&optional` | then elements that may be missing: `x`, `(x default)`, or `(x default supplied-p)`. A missing one gets `default` (`'()` unless given), which can use the variables before it, and `supplied-p` is `#t` if it was there, `#f` if not. `x` can be a pattern |
| `&rest x`, `&body x`, or a dot, `(a b . x)` | `x` gets the rest of the list |
| `&key` | then keyword arguments, from `:name value` pairs in the rest of the list: `x`, `(x default)`, or `(x default supplied-p)`, for `:x`. Another key is an error, unless `&allow-other-keys` follows |
| `&aux` | then more variables, not from the list: `x`, or `(x value)` |

It can also start with `&whole x`, for `x` to get the whole list. A list
with too few elements, or more than the pattern has room for, or a key it
doesn't have, is an error that shows the list and the pattern.

```lisp
(destructuring-bind (a (b c) . more) '(1 (2 3) 4 5) (list a b c more))   ; => (1 2 3 (4 5))
(destructuring-bind (name &optional (count 1)) '("BRK/B") (list name count))   ; => ("BRK/B" 1)
(destructuring-bind (symbol &key (rate 0.04) (months 3)) '("KO" :months 6)
  (list symbol rate months))                                     ; => ("KO" 0.04 6)
(destructuring-bind (a b) '(1 2 3) a)   ; raises LispError: destructuring-bind: (1 2 3) doesn't fit the pattern (a b): it has too many elements
```

It expands to a `let*`, with a variable for what is left of the list as it
goes and a check wherever the list might not fit: `(macroexpand-1
'(destructuring-bind (a b) x (+ a b)))` shows it, and `macros_init.lsp`
explains it.

#### with-columns
#### `(with-columns (column...) table body...)`
A macro that binds a variable to each listed column of a table, as `let`
would, then evaluates the body: `(with-columns (balance rate) loans
...)`. See "Tables", below.

### Choosing

`if` chooses between two expressions; `cond` between any number, by
test; `case` by matching a value against constants; `when` and `unless`
run a body only if a test is true or false. `and` and `or` stop as soon as
the answer is known.

#### if
#### `(if test conseq [alt])`
Evaluates `test`; if it is not `#f` (everything else — including `0` and
`'()` — counts as true), evaluates and returns `conseq`; otherwise
evaluates and returns `alt`, or `'()` if `alt` was omitted.

```lisp
(if (> 3 2) 'yes 'no)          ; => yes
(if (> 2 3) 'yes)              ; => ()  -- no alt given, test was false
```

#### cond
#### `(cond (test body...)... [(else body...)])`
Tries each clause's `test` in turn; for the first one that's true,
evaluates its `body...` and returns the value of the last expression. The
literal symbol `else` (not evaluated) always matches, if present. Returns
`'()` if no clause matches and there's no `else`.

```lisp
(cond ((= 1 2) 'no)
      ((= 1 1) 'yes)
      (else 'fallback))        ; => yes
```

#### case
#### `(case key-expr clause...)`
Picks one of several branches by matching a value against lists of
constants. It evaluates `key-expr` once, then finds the first clause whose
keys include that value, and evaluates that clause's body forms, returning
the last one's value. Each clause is one of:

| Clause | Matches |
|---|---|
| `((key1 key2 ...) body...)` | any of the keys |
| `(key body...)` | that one key |
| `(else body...)` | anything, if no clause before it matched; it must be the last clause (`otherwise` and `t` work the same, as in Common Lisp) |

The keys are symbols, numbers, or strings, **written without a quote**
(they aren't evaluated), and they're compared with `equal?`. If nothing
matches and there's no `else`, `case` returns `'()`. (To match the symbol `t`
itself, or `else`, put it in a list: `((t) body...)`.)

```lisp
(define (region state)
  (case state
    (("CA" "OR" "WA") 'west)
    (("NY" "NJ" "CT") 'northeast)
    (else 'other)))
(region "OR")                  ; => west
(region "TX")                  ; => other

(define (months-in term)
  (case term
    ((annual yearly) 12)
    (quarterly 3)
    (monthly 1)))
(months-in 'quarterly)         ; => 3
(months-in 'weekly)            ; => ()
```

`case` is short for a `cond` that tests each clause with `member`; the
example above becomes (with a `gensym` name, so `state` is evaluated only
once):

```
(let ((%case-key-1 state))
  (cond ((member %case-key-1 '("CA" "OR" "WA")) 'west)
        ((member %case-key-1 '("NY" "NJ" "CT")) 'northeast)
        (else 'other)))
```

To choose by a test rather than by matching constants (for example, a
range of values), use `cond`.

#### ecase
#### `(ecase key-expr clause...)`
`case`, except that a key that no clause has is an error that names the
keys it could have been (and there is no `else` clause).

```lisp
(ecase 'put ((call) 1) ((put) -1))                   ; => -1
(ecase 'swap ((call) 1) ((put) -1))
; an error: ecase: swap is none of (call put)
```

#### typecase, etypecase
#### `(typecase key-expr (type body...)... [(otherwise body...)])`, `(etypecase key-expr (type body...)...)`
The body of the first clause whose type `key-expr`'s value is of, as
`typep` (in "Comparison / equality / booleans") decides: `number`,
`integer`, `float`, `string`, `symbol`, `keyword`, `boolean`, `null`,
`pair`, `list`, `vector`, `date`, `hash-table`, `procedure`, `struct`, the
name of a struct type, or `t` (anything); or `(type...)`, any of several.
`'()` if no clause matches; `etypecase` makes that an error instead.

```lisp
(define (describe x)
  (typecase x
    (integer "a whole number")
    (number "a number")
    ((string symbol) "a name")
    (otherwise "something else")))
(describe 3)          ; => "a whole number"
(describe 2.5)        ; => "a number"
(describe 'x)         ; => "a name"
(describe '(1))       ; => "something else"
```

#### when, unless
#### `(when test body...)`, `(unless test body...)`
`when` evaluates the `body` forms if `test` is true; `unless` evaluates
them if `test` is false. Either returns the last body form's value, or
`'()` if the body didn't run. Use them in place of an `if` that has no
else branch, especially when there's more than one thing to do, since
they need no `begin`:

```lisp
(define balance 1000)
(define payments 0)
(when (> balance 0)
  (set! balance (- balance 250))
  (set! payments (+ payments 1)))
(list balance payments)        ; => (750 1)

(unless (> balance 0) 'paid-off)   ; => ()
(when (> balance 0) 'still-owing)  ; => still-owing
```

Remember that only `#f` is false: `0` and `'()` count as true, so
`(when 0 'yes)` is `yes`.

#### and
#### `(and expr...)`
Evaluates each expression in order, stopping and returning `#f` as soon as
one is false; if every expression is true, returns the value of the last
one. `(and)` (zero arguments) returns `#t`.

```lisp
(and 1 2 3)                    ; => 3  -- every expr true, returns the last
(and 1 #f 3)                   ; => #f -- stops at the first false one
```

#### or
#### `(or expr...)`
Evaluates each expression in order, stopping and returning the value of the
first one that's true; if none are, returns `#f`. `(or)` (zero arguments)
returns `#f`.

```lisp
(or #f #f 3)                   ; => 3  -- first true value
(or #f #f)                     ; => #f -- none were true
```

### Looping

`dolist` runs a body for each element of a list, a vector, or a generator; `dotimes` runs
it a number of times; `while` runs a body while a test is true; `do` steps
variables until a test is true; and `loop` is Common Lisp's loop, which can
count, step through lists, collect, sum, and more, in one form. `while`,
`do`, `dotimes`, and `dolist` each turn into a small local function that
calls itself to go around again; that call is a tail call, so a loop can
run any number of times without growing the stack, and the function's name
comes from `gensym`, so it can't clash with a name in your code.

**`(return [value])`** in the body of any of them leaves the loop at once,
and makes it return `value` (`'()` if there's none), as in Common Lisp. It
leaves the innermost loop it is **written in**, so it must be in the loop's own
body, not in a function the loop calls. To leave a function, use `return-from`:
see "Leaving early".

```lisp
(dolist (x '(3 8 12 5))
  (when (> x 10) (return x)))  ; => 12
```

#### dolist
#### `(dolist (var list-expr [result-expr]) body...)`
Common-Lisp-style iteration over a list, a vector, or a generator (whose
values it asks for one at a time: see "Generators"). Evaluates
`list-expr` exactly once, then for each element in turn binds `var` to it
and runs `body...` for side effects (`display`, `set!`, `vector-set!`, etc.
— like `map`, but for when you're looping for effect and don't want a
collected result). Once the elements are used up, `var` is rebound to `'()`
and `result-expr` is evaluated and returned (or `'()` if no `result-expr`
was given). A macro that expands into a self-recursive local function
(named with `gensym`, so it can't clash with your names), whose recursive
step is in tail position — so it runs in constant control-stack space no
matter how long the list is.

```lisp
(define total 0)
(dolist (x (list 1 2 3 4 5)) (set! total (+ total x)))
total                          ; => 15
(dolist (x #(10 20) total) (set! total (+ total x)))   ; => 45
```

#### dotimes
#### `(dotimes (var count [result-expr]) body...)`
Runs `body...` `count` times, with `var` bound to 0, 1, ..., `count` - 1,
then evaluates and returns `result-expr` (`'()` if there's none), with
`var` bound to `count`.

```lisp
(define total 0)
(dotimes (i 5 total)
  (set! total (+ total i)))    ; => 10  (0 + 1 + 2 + 3 + 4)
```

#### while
#### `(while test body...)`
Evaluates `test`; if it's true, evaluates the `body` forms, then starts
over. Stops the first time `test` is false, and returns `'()`. For
example, how many months until a balance falling 10% a month is below
500:

```lisp
(define balance 1000.0)
(define months 0)
(while (> balance 500)
  (set! balance (* balance 0.9))
  (set! months (+ months 1)))
months                         ; => 7
```

#### do
#### `(do ((var init [step])...) (end-test result...) body...)`
Common Lisp's `do` loop: a loop that steps one or more variables. It binds
each `var` to its `init`, then repeats:

1. If `end-test` is true, evaluate the `result` forms and return the value
   of the last one (`'()` if there are none).
2. Otherwise evaluate the `body` forms, give each `var` the value of its
   `step` (a `var` with no `step` keeps its value), and go back to 1.

The steps are all worked out before any variable changes, so every step
sees the values from the pass just finished. Often the steps do all the
work and there's no body:

```lisp
(do ((i 0 (+ i 1))
     (total 0 (+ total i)))
    ((= i 5) total))           ; => 10  (0 + 1 + 2 + 3 + 4)

(define (balance-after balance rate-percent payment n)
  (do ((month 0 (+ month 1))
       (b balance (- b (- payment (* b (/ rate-percent 1200))))))
      ((= month n) b)))
(round (balance-after 100000 6.0 599.55 12))   ; => 98772

; Fibonacci numbers: a's step uses the old b, and b's step the old a.
(do ((a 0 b)
     (b 1 (+ a b))
     (k 0 (+ k 1)))
    ((= k 10) a))              ; => 55
```

With a body, for side effects:

```lisp
(do ((year 2024 (+ year 1)))
    ((> year 2026))
  (display year)
  (newline))
```

prints `2024`, `2025`, and `2026` on separate lines.

Each variable must be written `(var init)` or `(var init step)`. Unlike
Common Lisp, a bare `var` (meaning "starts as `'()`") isn't accepted.

#### loop
#### `(loop clause...)`
Common Lisp's `loop`: a loop written as a list of **clauses**, which read a
little like English. Each clause says one thing: what to step through, what to
do on each pass, when to stop, what to give back. It's the loop to reach for
when you're stepping through a list or counting, and collecting, adding up,
or searching.

```lisp
(loop for i from 1 to 5 collect (* i i))                        ; => (1 4 9 16 25)
(loop for x in '(3 1 4 1 5) sum x)                              ; => 14
(loop for x in '(3 1 4 1 5) maximize x)                         ; => 5
(loop for x in '(1 2 3 4 5 6) when (> x 3) collect x)           ; => (4 5 6)
(loop for x in '(1 2 3) for y in '(a b c) collect (list x y))   ; => ((1 a) (2 b) (3 c))
(loop for x in '(1 2 3 4) thereis (and (> x 2) (* x 10)))       ; => 30

; Months until a balance growing 0.5% a month passes 300,000:
(loop for month from 1
      for balance = 200000 then (* balance 1.005)
      until (> balance 300000)
      finally (return month))                                   ; => 83
```

The loop goes round and round. On each **pass**, the clauses happen in the
order they're written. A stepping clause (`for x in list`) ends the loop when
it runs out. The loop's value is what its accumulating clause built up
(`collect` gives a list, `sum` a total), or, if it has none, `'()`, unless a
`return` or `finally` says otherwise. Write the stepping clauses (`for`,
`repeat`) first, and the clauses that do things after them, as in Common Lisp.
The **variables** are ones the loop makes: `x` and `i` above exist only in
the loop.

##### Stepping: `for`, `as`, `repeat`
`as` means the same as `for`. Give each `for` its own variable; `for x in
xs for y in ys` steps through both together and stops when the shorter runs
out.

| Clause | The variable is... |
|---|---|
| `for x in list` | each element of the list |
| `for x in generator` | each value of the generator, asked for when the loop is ready for it (see "Generators") |
| `for x on list` | the list, then what follows its first element, and so on |
| `for x across vector` | each element of the vector |
| `for i from 1 to 10` | 1, 2, ... 10 (`upto` means `to`; leave out `from` to start at 0) |
| `for i from 1 below 10` | 1, 2, ... 9 |
| `for i from 10 downto 1` | 10, 9, ... 1 (also `above 1` to stop before 1, and `downfrom 10 to 1`) |
| `for i from 0 to 100 by 25` | 0, 25, 50, 75, 100 (`by` is a positive step, up or down) |
| `for x = a then b` | `a` on the first pass, then `b` (which can use `x`, and other variables) on each later one |
| `for x = a` | `a`, worked out again on every pass |
| `for k being the hash-keys of table` | each key of a hash table; add `using (hash-value v)` for the value too |
| `for v being the hash-values of table` | each value; add `using (hash-key k)` for the key too |
| `repeat n` | (no variable) go round `n` times |

The list, vector, hash table, start, end, and step are worked out once, when
the loop starts.

```lisp
(loop for i from 0 to 100 by 25 collect i)                      ; => (0 25 50 75 100)
(loop for i from 10 downto 7 collect i)                         ; => (10 9 8 7)
(loop for x on '(1 2 3) collect x)                              ; => ((1 2 3) (2 3) (3))
(loop for x across #(1 2 3) sum x)                              ; => 6
(loop for x = 1 then (* x 2) repeat 5 collect x)                ; => (1 2 4 8 16)
(loop repeat 3 collect 'x)                                      ; => (x x x)
```

A variable in `for x in`, `on`, and `=` can be a **pattern**, which takes each
element apart: `(a b)` for a two-element list, `(key . value)` for a pair.
A `()` in a pattern skips that part, and a pattern with more variables than
there are elements gives the extra ones the value `'()`.

```lisp
(loop for (a b) in '((1 2) (3 4)) collect (+ a b))              ; => (3 7)
(loop for (name . rate) in '((a . 5) (b . 6)) collect (* rate 2))   ; => (10 12)
(loop for (a b c) in '((1 2)) collect (list a b c))             ; => ((1 2 ()))
```

##### Accumulating: `collect`, `append`, `sum`, `count`, `maximize`, `minimize`
Each takes an expression, worked out on every pass. (The `-ing` forms
work too: `collecting`, `summing`, ...)

| Clause | The loop returns |
|---|---|
| `collect x` | a list of the values of `x` |
| `append x` | a list of all the elements of the lists `x` (the lists aren't changed; `nconc` means the same) |
| `sum x` | the total of the values of `x` (0 if there were none) |
| `count test` | how many times the test was true (0 if none) |
| `maximize x` / `minimize x` | the largest / smallest value of `x` (`'()` if there were none) |

```lisp
(loop for x in '((1 2) (3) (4 5)) append x)                     ; => (1 2 3 4 5)
(loop for x in '(3 1 4 1 5) count (> x 2))                      ; => 3
(loop for x in '(3 1 4 1 5) minimize x)                         ; => 1
(loop for x in '() sum x)                                       ; => 0
```

Several clauses that collect share one list, in order: `collect x collect (* 10
x)` gives `(1 10 2 20 ...)`. Ones of different kinds can't share: `collect` with `sum` is
an error.

**`into`.** End an accumulating clause with `into var`, and it builds up the
variable `var` instead. The loop makes `var`, so it can be used in the loop's
later clauses, and in `finally`. The loop then has no value of its own; use
`finally (return ...)` to return what you like.

```lisp
(loop for x in '(3 1 4 1 5)
      sum x into total
      count #t into n
      finally (return (/ total n)))                             ; => 2.8
```

##### Conditions: `when`, `unless`, `if`
`when test clause [and clause]... [else clause [and clause]...] [end]`. The
clauses inside can be `do`, `return`, an accumulating clause, or another
`when`. `and` joins clauses in one branch. `unless` is `when` with the
branches swapped, and `if` is another word for `when`. An `else` goes with the
nearest `when`; write `end` to close one early.

```lisp
(loop for x in '(1 2 3 4) if (< x 3) collect x else collect (- x))    ; => (1 2 -3 -4)
(loop for x in '(1 2 3 4 5) unless (= x 3) sum x)                     ; => 12
(loop for x in '(1 2 3 4 5)
      when (> x 2) collect x into big and sum x into total
      finally (return (list big total)))                              ; => ((3 4 5) 12)
```

##### Ending the loop
| Clause | What it does |
|---|---|
| `while test` | ends the loop, at that point in the pass, when the test is false |
| `until test` | ends the loop when the test is true |
| `always test` | if the test is ever false, the loop ends at once and returns `#f`; otherwise it returns `#t` |
| `never test` | the same, for a test that is ever true |
| `thereis test` | if the test is ever true, the loop ends at once and returns its value; otherwise it returns `#f` |
| `return value` | leaves the loop, returning the value |

```lisp
(loop for i from 1 to 10 while (< i 4) collect i)               ; => (1 2 3)
(loop for x in '(1 2 3) always (> x 0))                         ; => #t
(loop for x in '(1 2 3) never (> x 2))                          ; => #f
(loop for x in '(1 2 3 4 5) when (> x 3) return x)              ; => 4
```

The loop's clauses after `while` or `until` don't happen on the pass that
ends it, but `finally` does. **`return` skips `finally`**, and so does a
failed `always`, `never`, or `thereis`.

##### Doing things, and before and after
| Clause | |
|---|---|
| `do form...` | evaluate the forms on every pass (any number of them; a form that's a list is part of the `do`, and a word starts the next clause) |
| `with x = a [and y = b]...` | variables that get their value once, at the start (`with x` alone starts as `'()`), and that you can change with `set!` |
| `initially form...` | evaluate the forms once, before the first pass |
| `finally form...` | evaluate the forms once, after the last pass |

```lisp
(loop with total = 0
      for x in '(1 2 3)
      do (set! total (+ total x))
      finally (return total))                                   ; => 6
```

##### Leaving a loop: `return`, `return-from`, and `named`
`(return value)` leaves the nearest loop and makes it return the value.
`(loop named search ...)` gives a loop a name, and
`(return-from search value)` leaves that one, from inside a loop inside it, say.

```lisp
(loop named search
      for i from 1 to 3
      do (loop for j from 1 to 3
               do (if (= (* i j) 6) (return-from search (list i j)))))   ; => (2 3)
(loop for x in '(1 2 3 4) do (if (> x 2) (return x)))          ; => 3
```

A `(loop clauses...)` whose first clause is a list, not a word, is the
**simple loop**: it repeats those forms until one does `(return value)`. It
needs a `return`.

Both must be **written inside the loop** that they leave, as in Common Lisp.
In a separate function that the loop calls, `return` is an error: "return: not
inside a loop". (Use `throw` and `catch` for that.) `return` leaves a `dolist`,
`dotimes`, `do`, or `while` the same way, and `return-from` a function: see
"Leaving early", next.

##### How it works, and how fast it is
`loop` is a macro that turns the clauses into ordinary code (a `let*` for the
variables, and a `while` round the pass), and the code is made once, the first
time the loop runs (see "A macro call is expanded once", under "Macros"). The
hidden variables it makes have `gensym` names, so they can't clash with
yours. To see the code for a loop, use `print-macroexpansion`:

```
(print-macroexpansion '(loop for x in prices when (> x 100) collect x))
```

`loop.lsp` explains the expansion, clause by clause. Each pass of a `loop`
does a little more bookkeeping than `do` does, so for simple work such as
adding numbers it takes about twice as long per pass. For the hottest loops over
numbers, use the vector functions (`vector-sum`, `vector-mul`, ...), which
work on a whole vector at once.

**Differences from Common Lisp.** False is `#f`, not `nil`. Not supported: `for ... and for ...` (stepping in parallel), the
variable `it`, `by` with `in` and `on`, `being the elements of`, type
declarations, `loop-finish`, and multiple values. Clause words are not
case-sensitive in Common Lisp but are here, so write them in lower case.

### Leaving early

A function returns the value of the last thing it does. To return sooner, from
the middle of it, use `(return-from name value)`, with the function's name; to
leave a loop sooner, use `(return value)`.

#### block, return-from
#### `(return-from name [value])` and `(block name body...)`
`return-from` leaves the function called `name` that it is written in, at
once, and makes it return `value` (`'()` if there's none). That can be from
inside a loop in the function, or inside a `lambda` that the function gives to
`map` or `for-each`:

```lisp
(defun first-over (limit numbers)
  "The first of the numbers that is over the limit, or #f if none is."
  (dolist (number numbers)
    (when (> number limit)
      (return-from first-over number)))
  #f)
(first-over 10 '(3 8 12 50))        ; => 12
(first-over 99 '(3 8 12 50))        ; => #f

(define (safe-ratio a b)
  (if (= b 0) (return-from safe-ratio 'none))
  (/ a b))
(list (safe-ratio 6 3) (safe-ratio 6 0))   ; => (2.0 none)
```

It works in a function made by `define`, `defun`, `labels`, `flet`, or
`defmethod`, and in a macro made by `defmacro`. (A `lambda` has no name to
give.) `(loop named name ...)` gives a loop a name to leave it by.

`block` gives a name to any other piece of code, so that a `return-from` can
leave it. It evaluates its body, and returns the last form's value:

```lisp
(block search
  (dolist (a '(1 2 3))
    (dolist (b '(4 5 6))
      (if (= (* a b) 10) (return-from search (list a b)))))
  'nothing)                         ; => (2 5)
```

In fact all of these are blocks: a function that uses `return-from` has its
body in a `block` with its name, and a loop is a block called `nil`, which is
the one that `return` leaves. A variable that is defined inside a block belongs
to the block, as in a `let`.

`return-from` goes to the block it is **written in**, which is what makes it
different from `throw`: a `throw` goes to whichever `catch` is running, so the
two can be in different functions. A `return-from` that isn't written inside
its block is an error, and so is one that runs after the block has finished
(in a `lambda` that was kept and called later). `unwind-protect` cleanups run
on the way out, and `catch-error` doesn't catch a `return-from`, since it isn't
an error.

```lisp
(return-from nowhere 5)
; an error: return-from: not inside anything called nowhere
(define keep (block b (lambda () (return-from b 1))))
(keep)
; an error: return-from: the block b has already finished
```

### Generators

A **generator** gives a series of values one at a time, and works each one out only when it is asked for. You write it as a
function that goes through the values in order, with a loop or in any other way, and gives each with `(yield value)`:

```lisp
(define-generator (count-from n)
  "The whole numbers from n on, without end."
  (while #t
    (yield n)
    (incf n)))

(define numbers (count-from 5))
(generator-next numbers)            ; => 5
(generator-next numbers)            ; => 6
(generator-next numbers)            ; => 7
```

What happens there, a step at a time:

1. `(count-from 5)` returns a generator. **None of the body has run yet.**
2. `(generator-next numbers)` runs the body until it comes to `(yield n)`. That gives the value, 5, and the body **pauses** there.
3. The next `generator-next` goes on from where the body paused, with its variables as they were: it adds 1 to `n`, goes around the
   loop, and pauses at the `yield` again.

The `while` has no end, but that does no harm: the body runs only as far as the next value, each time one is asked for. A
generator is worth using when:

- there is no end to the values, or you don't know beforehand how many you will need;
- there are too many to keep in memory at once, or each takes a while to work out, and you may stop early;
- you want to write how the values are found in one place, and what is done with them in another.

(Python's generators are the same thing. If you know them: `define-generator` is a `def` with a `yield` in it, `generator-next` is
`next`, and `yield-from` is `yield from`.)

**Using the values.** You will seldom need `generator-next`. `dolist`, `loop` (with `for x in`), and `for-each` go through a
generator as they go through a list, and `generator->list` makes a list of the values, or of the first few:

```lisp
(generator->list (count-from 1) 4)                          ; => (1 2 3 4)
(dolist (x (count-from 1))
  (when (> (* x x) 200) (return x)))                        ; => 15
(loop for x in (count-from 1)
      while (< x 10)
      when (odd? x) collect x)                              ; => (1 3 5 7 9)
```

**An example.** The balance of a loan, month by month, until it is paid off. The function knows how a loan is paid down, and
nothing about what the balances are for:

```lisp
(define-generator (loan-balances balance monthly-rate payment)
  "The balance after each payment, until the loan is paid off."
  (while (> balance 0)
    (set! balance (max 0 (- (* balance (+ 1 monthly-rate)) payment)))
    (yield (round balance))))

(generator->list (loan-balances 1000 0.01 300))             ; => (710 417 121 0)
(loop for balance in (loan-balances 200000 0.005 1500)      ; how many payments until half of it is left?
      for month from 1
      when (< balance 100000) return month)                 ; => 139
```

**One generator can use another**, so a long piece of work can be made of short steps. Each value goes through all of the steps
before the next one is started:

```lisp
(define-generator (only wanted? source)
  "The values of source for which wanted? is true."
  (dolist (x source)
    (when (wanted? x) (yield x))))

(define-generator (squares source)
  (dolist (x source) (yield (* x x))))

(generator->list (squares (only odd? (count-from 1))) 5)    ; => (1 9 25 49 81)
```

#### define-generator
#### `(define-generator (name param...) [documentation] body...)`
Defines a function called `name`, which returns a new generator each time it's called. The parameters are as `define`'s
(`&optional`, `&key`, and the rest), except that none can be called `yield`. A string first in the body is its documentation,
which `help` shows. The generator **finishes** when its body does; the value of the body's last form is ignored.
`(return-from name)` finishes it sooner:

```lisp
(define-generator (until-negative numbers)
  (dolist (x numbers)
    (when (< x 0) (return-from until-negative))
    (yield x)))
(generator->list (until-negative '(3 1 -4 1 5)))            ; => (3 1)
```

#### generator
#### `(generator body...)`
A generator without a function: evaluates to one new generator, whose body is `body...`. It can use the variables around it, as a
`lambda` can.

```lisp
(define coins (generator (yield 'heads) (yield 'tails)))
(generator->list coins)                                     ; => (heads tails)
(define (multiples n)
  (generator (loop for i from 1 do (yield (* i n)))))
(generator->list (multiples 7) 3)                           ; => (7 14 21)
```

#### yield
#### `(yield value)`
Gives `value` to whoever asked the generator for one, and pauses the generator's body until the next is asked for. It can be
anywhere in the body that an expression can: in a loop, a `let`, a `cond`, an argument of a call, a `catch-error`, or a function
that the body defines and calls. The value of the `yield` form itself is `'()`.

A `yield` belongs to the generator that it is **written in**. So it is an error outside a generator, and that includes a function
defined somewhere else that the generator calls. `yield` means this only in a generator's body: anywhere else, it can be the name of
a variable. (To work out the yield of a bond, use `bond-yield`.)

```lisp
(generator->list (generator (let ((x 1)) (yield x) (set! x 10) (yield (+ x 5)))))    ; => (1 15)
(yield 5)
; an error: unbound symbol: yield -- (yield value) gives a value from a generator, so it must be written inside ...
```

#### yield-from
#### `(yield-from source)`
Yields each element of `source`, which is a list, a vector, or another generator. It is how a generator can call itself, to go
through a tree:

```lisp
(generator->list (generator (yield 0) (yield-from '(1 2)) (yield-from #(3 4))))      ; => (0 1 2 3 4)

(define-generator (leaves tree)
  "Everything in a list of lists that isn't a list itself."
  (dolist (part tree)
    (if (list? part)
        (yield-from (leaves part))
        (yield part))))
(generator->list (leaves '(1 (2 (3 4)) () ((5)))))          ; => (1 2 3 4 5)
```

#### generator-next, generator-done?
#### `(generator-next g [default])`, `(generator-done? g)`
`generator-next` gives the next value of the generator `g`. When there are no more, it gives `default`; without a default, that is an
error. `(generator-done? g)` is `#t` if there are no more values. A generator can yield any value, even `#f` or `'()`, so test for the
end with `generator-done?`, and not by looking at the value:

```lisp
(define answers (generator (yield #f) (yield '())))
(list (generator-done? answers) (generator-next answers))   ; => (#f #f)
(list (generator-done? answers) (generator-next answers))   ; => (#f ())
(generator-done? answers)                                   ; => #t
(generator-next answers 'no-more)                           ; => no-more
(generator-next answers)
; an error: generator-next: the generator has no more values -- ...
```

To know whether there is another value, `generator-done?` has to run the body as far as the next `yield`. The value that it finds is
kept, and `generator-next` gives it.

#### generator->list
#### `(generator->list g [n])`
The values that `g` still has, as a list; or with `n`, the first `n` of them (fewer, if it finishes first). An endless generator needs
the `n`: without it, this never ends (in a notebook, Kernel > Interrupt stops it). A value is given only once, so what comes after
carries on from there:

```lisp
(define evens (generator (loop for i from 0 by 2 do (yield i))))
(generator->list evens 3)                                   ; => (0 2 4)
(generator->list evens 3)                                   ; => (6 8 10)
```

The functions that take a list, such as `map`, `filter`, `reduce`, and `length`, don't take a generator: give them
`(generator->list g)`.

#### generator?
#### `(generator? x)`
`#t` if `x` is a generator. (`(typep x 'generator)` is the same.) A generator prints as what it is doing:

```lisp
(define two (generator (yield 1) (yield 2)))
two                                                         ; => #<generator, not started>
(generator-next two)                                        ; => 1
two                                                         ; => #<generator, paused after 1 value>
(generator->list two)                                       ; => (2)
two                                                         ; => #<generator, finished after 2 values>
```

#### generator-close!
#### `(generator-close! g)`
You can simply stop using a generator before it finishes: nothing goes on running, and its memory is freed as any other value's is. The
exception is one that is paused inside an `unwind-protect`, or a macro that is made with one, such as `with-sqlite`. Its cleanup is
still to come, so the database stays open. `generator-close!` runs the cleanups, and the generator has no more values:

```lisp
(define cleaned? #f)
(define careful (generator (unwind-protect
                             (loop for i from 1 do (yield i))
                             (set! cleaned? #t))))
(generator->list careful 2)                                 ; => (1 2)
cleaned?                                                    ; => #f
(generator-close! careful)
cleaned?                                                    ; => #t
```

A generator that runs to its end, or is stopped by an error, does its cleanups itself.

#### permutations
#### `(permutations items)`
(In `lib/permutations.lsp`.) A generator of every order that the elements of the list `items` can be put in, each as a new list. The
first is `items` as it is, and they go on in the order of the elements' places in it:

```lisp
(generator->list (permutations '(a b c)))
; => ((a b c) (a c b) (b a c) (b c a) (c a b) (c b a))
```

A list of `n` elements has `n!` of them, which is soon a great many: 40,320 for 8 elements, and 3,628,800 for 10. So go through them one
at a time, and stop when you have what you want. Here is the digits' puzzle SEND + MORE = MONEY made smaller, TO + GO = OUT:

```lisp
(dolist (digits (permutations '(0 1 2 3 8)))
  (destructuring-bind (t-digit o g u unused) digits
    (when (= (+ (* 10 t-digit) o (* 10 g) o)
             (+ (* 100 o) (* 10 u) t-digit))
      (return (list :t t-digit :o o :g g :u u)))))          ; => (:t 2 :o 1 :g 8 :u 0)
```

Each element counts as a different one, even if some are equal: `'(a a)` has two permutations, both `(a a)`. The only permutation of the
empty list is the empty list.

#### What to know about generators

**Errors.** An error in the body reaches whoever asked for the value, with its usual message, and the generator can't go on after it.
Asking it again is an error that repeats the first one, so that a generator that failed isn't taken for one that finished:

```lisp
(define ratios (generator (dolist (x '(2 0 4)) (yield (/ 1 x)))))
(generator-next ratios)                                     ; => 0.5
(catch-error (generator-next ratios) (message) message)     ; => "/: division by zero"
(generator-next ratios)
; an error: the generator was stopped by an error, so it can't give any more values. The error was: /: division by zero
```

**A `yield` can't be in a function that a builtin calls**, such as the `lambda` given to `map`, `for-each`, `sort`, or `apply`. The
builtin is written in Python, and can't be paused in the middle. (Nor can a backquote, so a `yield` can't be after one of its
commas.) Use a loop:

```lisp
(generator->list (generator (for-each (lambda (x) (yield x)) '(1 2 3))))
; an error: yield: the generator can't pause here, where something else is waiting for a value: ...
(generator->list (generator (dolist (x '(1 2 3)) (yield x))))      ; => (1 2 3)
```

**A special variable** (see `defvar`) that a generator binds with `let` keeps the new value while the generator is paused inside that
`let`, for the rest of the program too, until the generator goes on and leaves it. (The same is true of `with-vector-precision`.) So
yield after the `let`, and not inside it.

**What it costs.** Little: a `dolist` over a generator of 20,000 numbers takes about 13 microseconds a number, less than making a
list of them and then going through that. But each generator that a value passes through adds about 8 microseconds, which counts
in a recursion with `yield-from`, where a value from ten levels down passes through ten of them. If that is too slow, make a single
generator, with a function inside it that calls itself; for the 2,048 leaves of a tree 11 levels deep, that takes less than a tenth of the time:

```lisp
(define-generator (leaves-of tree)
  (define (visit part)
    (cond ((pair? part) (visit (car part)) (visit (cdr part)))
          ((not (null? part)) (yield part))))
  (visit tree))
(generator->list (leaves-of '(1 (2 (3 4)) () ((5)))))       ; => (1 2 3 4 5)
```

### Structs

`defstruct` defines a record type with named slots (and its constructor,
accessors, and predicate); `with-struct` makes a struct's slots into
variables for the length of a body. The rows of a table (see
`table-rows`, under "Tables") are structs too.

#### defstruct
#### `(defstruct name slot...)`, `(defstruct (name (:include parent [slot-override...]) (:required-methods generic-function...)) slot...)`
Common-Lisp-style record type. Each `slot` is either a bare symbol (default
value `'()`) or `(slot-name default-expr)` — e.g. `(visible #t)`. Defines,
and binds into the current environment:

- `make-<name>` — a keyword-argument constructor (`:slot-name value ...`,
  any order, each optional — an ordinary application of "Keyword
  arguments", below, not a separate mechanism). A slot's `default-expr` is
  evaluated once per call, in an environment where earlier slots are
  already bound (so later defaults can refer to them), if that slot's
  keyword wasn't supplied.
- `<name>-<slot>` — an accessor, for each slot. A slot is declared once: naming it twice (including once in `:include` and
  again in the slot list) is an error.
- `<name>-<slot>-set!` — a setter, for each slot (slots are mutable).
- `<name>?` — a predicate.
- `copy-<name>` — a shallow copy: a new, independent struct with the same
  slot values (the values themselves aren't copied). Accepts an instance
  of `name` or any type that `:include`s it, and copies using the
  instance's own actual type, so `(copy-point a-point-3d-instance)`
  correctly returns another `point-3d`, not a plain `point` missing its
  `z`.

**Naming gotcha:** `<name>-<slot>` is a fixed, predictable name — don't
`define` your own function under that exact name (e.g. as a slot's
`default-expr`, meaning to override it) expecting it to be preserved:
`defstruct` binds its own accessor under that name *after* recording the
slot's (still-unevaluated) default, so by the time the default actually
gets evaluated (when the constructor runs), the accessor has already taken
that name over. Give override-implementation functions a distinct name
instead (see the worked example under "Structs", below, for the pattern
this comes up in).

```lisp
(defstruct point x y (label "origin"))
(define p (make-point :x 1 :y 2))
(point-x p)                    ; => 1
(point-label p)                ; => "origin"  (default, wasn't supplied)
(point-x-set! p 99)
(point-x p)                    ; => 99
(point? p)                     ; => #t
```

A struct prints as `#S(name :slot1 val1 :slot2 val2 ...)`, in declared slot
order. `struct?`, `struct-ref`, `struct-set!`, and `struct-type-name` (see
"Structs" under Built-in functions) work generically on any struct
instance by slot-name symbol, without needing the type-specific accessor
names — useful when writing code that works across struct types.

**A struct reads back as it prints.** `#S(name :slot value ...)`, written in a program or in text that `read-from-string` reads, is the
struct that `(make-name :slot value ...)` makes, as in Common Lisp: the slots it leaves out have their defaults, and the values are data,
not evaluated (`#S(point :x (+ 1 2))` has the list `(+ 1 2)` in its `x`). The type has to be defined by then: a `#S(...)` is made when the
form it is in is evaluated, so it can follow its `defstruct` in the same file or notebook cell. So a struct can be written to a file with
`write-to-string` and read back with `read-from-string` (see "Saving a deal, and loading it" in the CMO manual).

```lisp
(defstruct point x y (label "origin"))
#S(point :x 1 :y 2)                                   ; => #S(point :x 1 :y 2 :label "origin")
(point-y '#S(point :x 1 :y 2))                        ; => 2
(define p (make-point :x 3 :y (list "a" 4)))
(equal? p (read-from-string (write-to-string p)))     ; => #t
```

The other option, `(:required-methods generic-function...)`, names the generic functions that every instance, of this type or of
a type that includes it, must have a method of; making one without is an error. See `defgeneric`, below.

**Inheritance** — `(defstruct (name (:include parent)) slot...)` gives
`name` every one of `parent`'s slots (in `parent`'s own order) plus its own
new `slot`s appended after, exactly CL's `:include`. `parent` must already
be defined (with `defstruct`, earlier). Every accessor/setter/predicate
`parent` itself defined — `parent-<slot>`, `parent-<slot>-set!`, `parent?`
— also accepts an instance of `name` (or of anything that includes `name`,
transitively): a subtype instance can stand in anywhere an instance of its
supertype is expected, the same way a *value* can, so `parent-x` and
`name-x` read the identical slot on a `name` instance. `name?` is only true
for `name` (and its own descendants) — not for a plain `parent` instance,
which lacks `name`'s own new slots entirely.

```lisp
(defstruct point x y)
(defstruct (point-3d (:include point)) z)
(define p (make-point :x 1 :y 2))
(define c (make-point-3d :x 10 :y 20 :z 30))

(point-3d-x c)                 ; => 10
(point-x c)                    ; => 10   -- parent's own accessor works on a child instance
(point? c)                     ; => #t   -- c is-a point too
(point-3d? p)                  ; => #f   -- p is not a point-3d
```

An inherited slot's default can be overridden — its position in the slot
order doesn't change, only the default value a bare `(make-name)` call
gives it — either inside the `:include` clause itself, CL's own syntax
(`(:include parent (slot new-default))`), or, equivalently and more simply,
by just redeclaring that slot name in `name`'s own slot list:

```lisp
(defstruct animal (name "unknown") (legs 4))
(defstruct (bird (:include animal (legs 2))) can-fly)   ; CL's :include syntax
(defstruct (spider (:include animal)) (legs 8) has-web) ; equivalent: redeclare it below
```

Multi-level inheritance (a struct `:include`ing one that itself `:include`s
another) works the same way, transitively — a grandparent's accessors work
on a grandchild instance, and `grandparent?`/`parent?`/`child?` are all
true for it.

#### with-struct
#### `(with-struct struct-expr body...)`
Evaluates `struct-expr` (once) — an instance of **any** `defstruct` type — and
binds **every one of its slot names** to that slot's value, exactly as `let`
would: in a fresh child scope, after which `body...` runs (implicit `begin`)
and its last value is returned. It saves writing `(point-x p)`, `(point-y p)`,
… for every slot a body uses, and it works the same way on every struct type,
because the names it binds come from the instance itself. For an instance of
a type that `:include`s another, the inherited slots are bound too.

```lisp
(defstruct point x y (label "origin"))
(define p (make-point :x 3 :y 4))

(with-struct p (sqrt (+ (* x x) (* y y))))   ; => 5.0
(with-struct p label)                        ; => "origin" -- every slot is bound,
                                              ;    including ones left at their default

(defstruct (point-3d (:include point)) z)
(with-struct (make-point-3d :x 1 :y 2 :z 3)
  (list x y z))                              ; => (1 2 3) -- inherited slots too
```

Because it's `let`, not a live alias:

- **The variables are copies of the slot values at entry.** `set!` on one
  changes only that local variable; to change the struct itself, use its
  setter (`point-x-set!`) or `struct-set!`. Likewise, a setter called inside
  the body doesn't update the already-bound variable.
- **Slot names shadow** same-named outer variables (and functions) inside
  the body, and only there — outside the form, nothing changes. Every other
  variable in scope stays visible. A slot named like a function you also
  call in the body (say, a slot called `list`) hides that function for the
  body, so it's worth knowing the struct's slot names at the call site.
- **`define` inside the body is local** to the `with-struct` scope.
- Closures created in the body (`lambda`) capture the bound slot variables.
- Forms nest; an inner struct's slots shadow an outer one's of the same name.
- The body is in **tail position**, like `let`'s: the last body expression
  is evaluated with no frame left behind, so a self-recursive loop written
  through `with-struct` runs in constant control-stack space.

Raises `LispError` if `struct-expr` isn't a struct instance, or if it's
missing entirely.

**Why a special form and not a `defmacro`?** Which names to bind depends on the
struct's *runtime value* (its type's slot list). A macro transformer only
receives the call site's unevaluated source — the symbol `p`, not the struct
`p` holds — and runs in its own defining environment rather than the caller's,
so it can't look inside a struct that lives in a local variable. It's the same
reason `breakpoint`, below, has to be a special form: it needs the caller's
real environment. See `with_struct_example.lsp` for a worked example.

### Errors and cleanup

`catch-error` catches an error and carries on (or only the errors of a kind,
such as a web site that can't be reached); `unwind-protect` makes sure
cleanup code runs however a body finishes; `catch` and `throw` jump out of
a computation early; `assert` stops with an error if something that must be
true isn't; `with-sqlite` opens a database and always closes it.

#### catch-error
#### `(catch-error protected-expr (var) [:only kinds] handler-body...)`
Evaluates `protected-expr`; if it raises an error, binds `var` to the
error's message (a string) and evaluates `handler-body...` (implicit
`begin`) instead, whose value becomes `catch-error`'s own. If
`protected-expr` succeeds, its value is returned directly and
`handler-body` never runs. Without this, any error — from `error`, or from
a builtin (`sqrt` of a negative number, an out-of-range `vector-ref`, ...)
— propagates all the way to the top and ends the script; this is the only
way Lisp code itself can catch one and keep going. Running out of memory,
the process being interrupted, or a program nested too deeply (see "How
deep evaluations can nest", below) isn't caught: those keep propagating
exactly as if this weren't here. To evaluate more than one protected
expression, wrap them in a `begin`.

```lisp
(catch-error (/ 1 0) (e) (display "division failed: ") (display e))
; prints: division failed: /: division by zero

(define (safe-sqrt x)
  (catch-error (sqrt x) (e) -1))     ; -1 instead of crashing on a negative x
(safe-sqrt -4)                       ; => -1
(safe-sqrt 16)                       ; => 4.0
```

**Catching only the problems you expect.** Most errors are mistakes in a program, and a handler that catches every error hides
them too. Some are problems a program can expect and get past, such as a web site that can't be reached. An error can have a
**kind**, a name for such a problem, and `:only`, after the variable, catches only the errors of the kinds it names (a symbol,
or a list of them); every other error passes on, as if the `catch-error` weren't there:

```
(catch-error protected-expr (var) :only (kind...) handler-body...)
```

The kind the interpreter gives is **`network`**: a web site that can't be reached, doesn't answer in time, or says it can't
answer now (HTTP 500 and up, 429 for too many requests, or 408). Every function that downloads raises it -- `http-get-text`
and the others built on it (FRED, the Treasury's curves, the SEC, and the rest of "Getting data" in the library manual), Google,
Schwab, and tastytrade. A page that isn't there (HTTP 404), or a sign-in that has run out (401), is not a network error: trying
later won't fix it. Your own code gives an error a kind with `(error :kind 'name message...)`. `break-on-error` still stops
for an error that a `catch-error` with `:only` won't catch.

```lisp
(define (latest-curve)
  (catch-error (treasury-par-curve) (message) :only (network)
    (display "The Treasury's site can't be reached, so the saved curve is used: ") (display message) (newline)
    (load-variables "curve.json")
    saved-curve))

(catch-error (error :kind 'network "site down") (m) :only (network) m)    ; => "site down"
(catch-error (catch-error (car 5) (m) :only (network) 'offline)            ; car's error isn't a network error,
             (m) m)                                                        ; so the outer one catches it => "car: not a pair: 5"
```

#### ignore-errors
#### `(ignore-errors form...)`
The value of the last form, or `#f` if any of them has an error, which is
then forgotten. (Common Lisp's gives `'()`.) Keep it for the errors you
expect: it hides mistakes as well.

```lisp
(ignore-errors (string->number "12"))     ; => 12
(ignore-errors (car 5))                   ; => #f
```

#### handler-case
#### `(handler-case expression (kind (var) body...)...)`
The value of `expression`; or, if it has an error, the value of the body of
the first clause for the error's kind (see "Catching only the problems you
expect", under `catch-error`), with `var` bound to the error's message. A
clause whose kind is `error` (or `t`) takes an error of any kind, so it goes last.
An error of a kind no clause names goes on, as if the `handler-case`
weren't there, and so does an error in a clause's body. `var` can be left
out: `(kind () body...)`. It is made of `catch-error`s, one for each clause.

```lisp
(handler-case (error :kind 'network "site down")
  (network (message) (list 'offline message))
  (error (message) (list 'broken message)))           ; => (offline "site down")
(handler-case (car 5)
  (network (message) 'offline)
  (error (message) (list 'broken message)))           ; => (broken "car: not a pair: 5")
(handler-case (+ 1 2) (error () 'never))               ; => 3
```

#### unwind-protect
#### `(unwind-protect protected-expr cleanup-expr...)`
Evaluates `protected-expr` and returns its value, but always runs the
`cleanup-expr`s afterwards, however `protected-expr` finishes: normally,
with an error, or by a `throw` (see `catch`, below). An error still
carries on after the cleanup runs; `unwind-protect` doesn't catch it, it
only makes sure the cleanup happens. Use it to release something that
must not be left behind, such as an open database connection or a
redirected output file. (`with-sqlite`, below, is built on it.) To protect more than one expression, wrap them in a `begin`.

```lisp
(define events '())
(unwind-protect (+ 1 2)
  (set! events (cons 'cleaned-up events)))     ; => 3
events                                      ; => (cleaned-up)

(catch-error
  (unwind-protect (car 5)                ; an error...
    (set! events (cons 'again events)))        ; ...but this still runs
  (e) e)                                 ; => "car: not a pair: 5"
events                                      ; => (again cleaned-up)
```

Nested `unwind-protect`s run their cleanups innermost first. If a cleanup
expression itself has an error, that error is the one reported.

#### catch throw
#### `(catch tag body...)` and `(throw tag [value])`
A way to jump out of the middle of something, such as a loop or a deep
chain of function calls, with a value. `catch` evaluates `tag`, then the
`body` forms, and normally returns the last one's value. But if
`(throw tag value)` runs while the body is running, whether in the body
itself or in any function it calls, everything in between stops at once,
and `catch` returns `value` (`'()` if there's no value). `throw` is an
ordinary function. `catch` and `throw` work as they do in Common Lisp. (To
leave the function or the loop that you are writing, `return-from` and `return`
are simpler: see "Leaving early".)

```lisp
; The first negative number in a list, or '() if there isn't one --
; stopping as soon as it's found.
(define (first-negative lst)
  (catch 'found
    (dolist (x lst)
      (if (< x 0) (throw 'found x)))
    '()))
(first-negative (list 3 1 -4 1 -5))   ; => -4
(first-negative (list 3 1))           ; => ()

; Leaving a loop that would otherwise run forever.
(define i 0)
(catch 'stop
  (while #t
    (set! i (+ i 1))
    (if (= i 10) (throw 'stop i))))   ; => 10
```

- **Tags.** The tag is usually a quoted symbol, like `'found`. A throw goes
  to the innermost running `catch` whose tag matches: the same symbol,
  string, or number (`0` doesn't match `#f`, and `'x` doesn't match `:x`).
- **No catch.** A `throw` with no matching `catch` running is an error.
- **Cleanup still runs.** `unwind-protect` cleanups between the `throw`
  and the `catch` run on the way out.
- **Not an error.** A throw is not an error, so `catch-error` doesn't
  intercept it; and `catch` doesn't intercept errors (use `catch-error`
  for those).

```lisp
(catch 'a (catch 'b (throw 'a 1)) 2)                       ; => 1  (the outer catch gets it)
(catch 'x (catch-error (throw 'x 'ok) (e) 'not-this))      ; => ok
(throw 'nowhere 1)          ; an error: nothing catches nowhere
```

**How deep evaluations can nest.** An ordinary call of a function by itself
can go as deep as memory allows, and so can one inside a `catch-error`, a
`catch`, or an `unwind-protect`. But the function that `map` calls is run in
an evaluation of its own, inside the one that is running, and that uses some
of Python's own stack. So a function that calls itself *through* `map`,
`filter`, `apply`, `eval`, or `load` can go only about 1,500 deep, and so can
a generator that asks another for a value, which asks another, and so on.
After that it stops with the error "the program is nested too deeply".
`catch-error` doesn't catch this error: a handler that did would carry on
with a wrong value from the middle of the calls.

```lisp
(define (depth tree)                 ; how deeply a list of lists is nested
  (if (pair? tree) (+ 1 (apply max 0 (map depth tree))) 0))
(depth '(1 (2 (3 (4)))))             ; => 4
(define (forever) (+ 1 (apply forever '())))
(catch-error (forever) (e) 'caught)
; an error: the program is nested too deeply: ...
```

#### assert
#### `(assert test [message...])`
Does nothing (and returns `'()`) if `test` is true. If it's false, stops
with an error that shows the test itself, plus the message if you give
one. The message is any number of values, shown with spaces between them,
as `error` shows its arguments. Use it to check something that must be
true for the rest of the program to make sense, such as the input data
or a result along the way:

```lisp
(define balance -5)
(assert (>= balance 0))
; an error: assert: (>= balance 0) is false
(assert (>= balance 0) "balance went negative:" balance)
; an error: assert: (>= balance 0) is false: balance went negative: -5
(assert (< balance 0))         ; => ()
```

`assert` is a macro, not a function, so it can put the test's source code
into the message, not just its value (`#f`). The message is evaluated
only if the test fails.

#### with-sqlite
#### `(with-sqlite (var path) body...)`
Opens the SQLite database at `path` (creating it if it doesn't exist),
binds `var` to the connection, and evaluates the `body` forms, returning
the last one's value. **The connection is always closed afterwards**, even
if the body stops with an error or a `throw`, so it's never left open:

```lisp
(with-sqlite (conn "loans.db")
  (sqlite-write-table conn "pools" pools 'replace)
  (sqlite-query conn "SELECT count(*) AS n FROM pools"))
```

It's `sqlite-open`, then the body inside an `unwind-protect` whose cleanup
is `sqlite-close`:

```
(let ((conn (sqlite-open "loans.db")))
  (unwind-protect
      (begin (sqlite-write-table conn "pools" pools 'replace)
             (sqlite-query conn "SELECT count(*) AS n FROM pools"))
    (sqlite-close conn)))
```

Changes are saved as each statement runs (connections use SQLite's
autocommit mode), so there's nothing to commit before the connection
closes. Once the body is done, `var` is gone and the connection is
closed, so return what you need from the database as the body's value.

### Quoting

`quote` gives an expression as data, unevaluated; `quasiquote` does the
same with holes to fill in — the usual way to build code in a macro.

#### quote
#### `(quote expr)`
Returns `expr` completely unevaluated, as literal data. `'expr` is reader
sugar for this.

```lisp
(quote (a b c))                ; => (a b c)
'(a b c)                       ; => (a b c) -- the common way to write it
```

#### quasiquote
#### `` (quasiquote template) ``
Like `quote`, but `(unquote expr)` (written `,expr`) inside the template is
replaced by the *value* of evaluating `expr`, and `(unquote-splicing expr)`
(written `,@expr`) as a list element splices in the *elements* of evaluating
`expr` (which must itself evaluate to a list) rather than the list itself.
`` `template `` is reader sugar for `(quasiquote template)`. Nested
quasiquotes shield their own `,`/`,@` from an outer one (each nesting level
increments a depth counter; an unquote only actually evaluates once depth is
back down to the matching level). Works inside vector literals too, splicing
each element. See "Macros", below, for why this matters.

```lisp
(let ((x 3))
  `(x is ,x and doubled is ,(* x 2)))
; => (x is 3 and doubled is 6)

(let ((rest (list 2 3)))
  `(1 ,@rest 4))               ; => (1 2 3 4) -- splices the LIST's elements in
```

### Macros

`defmacro` defines a macro: a procedure that is given the code it was
called with and returns new code to run in its place.

#### defmacro
#### `(defmacro name (params...) body...)`
Defines `name` as a macro — see "Macros", below, for the full explanation.
`params` supports the same fixed/dotted/bare-symbol shapes `lambda` does,
plus `&key` — see "Keyword arguments", below. Returns `name`.

```lisp
(defmacro my-unless (test then) `(if (not ,test) ,then '()))
(my-unless (> 1 2) 'shown)     ; => shown -- see "Macros" for why this needs
                                ;    to be a macro, not a plain function
```

`(defmacro name (params...) body...)` defines a macro. The difference from
a procedure: when you call `name`, its arguments are NOT evaluated first —
`params` are bound to the call site's raw, unevaluated source expressions
(as data: symbols, pairs, literals), `body...` runs to compute a new
expression from them (the "expansion"), and THAT expression is evaluated,
in your calling environment, in place of the original call. This lets a
macro see and rearrange the code it was called with, which a function
never can (a function's arguments are already values by the time it runs).

`` `template `` (quasiquote) is the natural way to build an expansion:
it's like `'template` (quote), except `,expr` inside it splices in the
*value* of `expr`, and `,@expr` splices in the *elements* of `expr` (which
must evaluate to a list) rather than the list itself. Quasiquote nests
correctly, and works outside of macros too — anywhere you want "mostly
literal data with a few computed pieces."

```lisp
; my-unless: the mirror image of `if` with no else-branch. Can't be
; written as a plain function -- a function would evaluate `then`
; regardless of whether `test` was true. (The standard `unless`, in
; macros_init.lsp, is the same idea with any number of body forms.)
(defmacro my-unless (test then)
  `(if (not ,test) ,then '()))
(my-unless (> 1 2) 'shown)     ; => shown

; swap!: mutates two variables in place. No function could do this either
; -- a function only ever sees the VALUES of its arguments, never the
; variables (names) themselves, so it has nothing to set!.
(defmacro swap! (a b)
  `(let ((tmp ,a))
     (set! ,a ,b)
     (set! ,b tmp)))
(define p 1) (define q 2)
(swap! p q)
(list p q)                     ; => (2 1)
```

`defmacro` supports variadic parameters too (see above), so a macro that
takes a variable-length body can collect it with a dotted or bare-symbol
parameter instead of requiring the caller to wrap multiple statements in a
single `(begin ...)`:

```lisp
(defmacro my-or (. exprs)
  (if (null? exprs)
      #f
      `(let ((t ,(car exprs)))
         (if t t (my-or ,@(cdr exprs))))))
(my-or #f #f 3 4)              ; => 3
```

`gensym` (see Metaprogramming, below) is the standard tool for avoiding
accidental variable capture in a macro like this by hand — e.g. the `t`
above would shadow a caller's own variable named `t`; a hand-written macro
meant for wider use would bind `(gensym)`'s result instead of a fixed name.

**What goes wrong without `gensym` — the old `while`.** `while` used to be
defined in `init.lsp` like this, with its loop function always named
`%loop`:

```lisp
(defmacro old-while (test body)
  `(let ()
     (define (%loop)
       (if ,test
           (begin ,body (%loop))
           '()))
     (%loop)))
```

It works — unless the caller's own code uses the name `%loop`. Suppose
you have a function that happens to have that name, and call it in the
loop's body:

```lisp
(define payments 0)
(define (%loop) (set! payments (+ payments 1)))   ; your function

(define month 0)
(old-while (< month 3)
  (begin
    (set! month (+ month 1))
    (%loop)))                  ; meant to call your function
payments                       ; => 0, not 3
```

`macroexpand-1` shows why:

```lisp
(let ()
  (define (%loop)
    (if (< month 3)
        (begin (begin (set! month (+ month 1))
                      (%loop))          ; your call...
               (%loop))                 ; ...and the macro's own call
        '()))
  (%loop))
```

Your body is pasted inside the macro's `let`, where `%loop` means the
macro's loop function. So your `(%loop)` calls that instead of your
function. It restarts the loop from inside its own body, `month` still
climbs to 3 and the loop ends, and your function never runs. There's no
error, just a wrong answer. A name starting with `%` is unlikely in code
you write yourself, which is why the old version usually worked, but
nothing stopped it from happening.

The `while` in `macros_init.lsp` asks `gensym` for the name instead, each
time the macro is expanded:

```lisp
(defmacro while (test . body)
  (let ((loop-name (gensym "while-loop")))
    `(let ()
       (define (,loop-name)
         (if ,test
             (begin ,@body (,loop-name))
             '()))
       (,loop-name))))
```

Each `while` now gets a symbol printed as something like
`%while-loop-12`. It can't be confused with anything the caller wrote,
even a function the caller named `%while-loop-12` (see `gensym`, below),
so the example above gives `3`. (It also takes any
number of body forms, via `. body` and `,@body`, so the `begin` isn't
needed.)

**Another example — a `while` variant that leaks its own loop
counter.** A fixed name can also capture one of the caller's *variables*.
A natural variation — a `while` that also exposes a running iteration
count to its body — shows this failure concretely:

```lisp
; count-while: like while, but the body can read `i` for "how many times
; has this loop run so far". Looks reasonable... until `i` collides with
; a variable the CALLER already had a different use for.
(defmacro count-while (test body)
  `(let ((i 0))
     (define (%loop)
       (if ,test
           (begin ,body (set! i (+ i 1)) (%loop))
           i))
     (%loop)))
```

Nest two of these to walk a 3x3 grid, using a variable also called `i` (an
extremely ordinary name to reach for) to total up how many inner-loop steps
ran across the whole grid:

```lisp
(define i 0)                   ; MY total inner-loop step count, unrelated
(define row 0)                 ; to count-while's own internal `i`
(count-while (< row 3)
  (begin
    (define col 0)
    (count-while (< col 3)
      (begin
        (set! i (+ i 1))       ; "increment my total" -- or so it looks
        (set! col (+ col 1))))
    (set! row (+ row 1))))
i                              ; => 0, NOT 9 -- silently wrong, no error
```

Every `,body` gets spliced directly into the macro's own `(let ((i 0)) ...)`
template, so *every* `i` written inside a `count-while` body — at any
nesting depth — resolves to that call's own freshly bound `i`, not the
caller's outer variable of the same name. The outer `i` defined at the top
is never touched; `count-while`'s `set!` calls are all silently redirected
to internal counters that get thrown away the moment each `let` scope exits.
Nothing raises an error — the bug is a wrong answer, not a crash, which is
exactly what makes hand-written macro hygiene bugs painful to track down.

The fix: generate a fresh, guaranteed-unique symbol for the counter each
time the macro is *expanded* (not once at `defmacro` time — each call site
needs its own), and splice that symbol in everywhere the fixed name `i`
used to appear:

```lisp
(defmacro count-while (test body)
  (let ((cnt (gensym "count")))
    `(let ((,cnt 0))
       (define (%loop)
         (if ,test
             (begin ,body (set! ,cnt (+ ,cnt 1)) (%loop))
             ,cnt))
       (%loop))))
```

The outer `(let ((cnt (gensym "count"))) ...)` is the macro's OWN body —
ordinary Lisp code that runs once per expansion, computing a new symbol
like `%count-7`, unrelated to (and unable to collide with) anything a user
could type. Substituted via `,cnt`, that generated symbol — not the literal
name `i` — is what ends up bound by the template's `let`. Re-running the
exact same nested example above with this version now correctly prints `9`
— the caller's own `i` was never shadowed, because nothing inside either
`count-while` expansion is named `i` anymore. `(macroexpand-1 ...)` (see
Metaprogramming, below) is a good way to see this difference directly —
expanding a `count-while` call with each version shows the fixed `i` versus
a generated `%count-N` in exactly the position that matters.

**A macro call is expanded once.** The first time a call such as
`(when (> x 0) ...)` is evaluated, the macro runs and produces the code, and
that code is remembered for that call. Every later evaluation of the same
call — the next time the function it's in is called, or the next time round a
loop — uses the remembered code, without running the macro again. A big macro
such as `loop` takes milliseconds to expand, so without this, a `loop` in a
function called 10,000 times would spend most of its time expanding. (The
`case` macro used to cost about nine times a hand-written `cond` for the same
reason.) Things to know:

- The macro sees only its arguments, and the expansion is the same each time,
  as it is in Common Lisp. A macro that also reads a global variable while
  it expands, or counts how often it's expanded, is expanded once, with
  whatever it found the first time.
- Redefining the macro with `defmacro` makes every existing call expand
  again, with the new definition. Redefining a *function* that the macro's
  body calls doesn't: the calls already in your functions keep their old
  expansions, until you `define` the function that contains the call again.
- `macroexpand` and `macroexpand-1` always expand afresh. `(verbose 3)`
  logs an expansion when it's made: the first time the call is evaluated.
- Two calls that only look alike are separate. Code you build and run with
  `eval` is a new list each time, so it's expanded each time.

A macro's own body, while it's still computing an expansion, is evaluated
by an ordinary (recursive) Python function call, not the fully
tail-call-optimized evaluator loop — so a transformer that itself did deep
non-tail recursion while *building* its expansion would be bounded by
Python's own recursion limit. This essentially never matters in practice
(a transformer builds a piece of code; it doesn't loop over runtime data),
and it does NOT affect the code a macro expands *to* — once the expansion
is produced, it's evaluated by the ordinary trampoline, tail calls and all
(see "Tail calls", at the start of "Special forms and standard macros").

### Debugging

`breakpoint` stops the program where it appears and opens the debug REPL;
`backtrace` shows the calls in progress. The debugging functions (`break`,
`set-debug-hook!`, `locals`, ...) are in "Debugging", under "Built-in
functions".

#### breakpoint
#### `(breakpoint [message])`
Opens a nested, blocking debug REPL right where it appears, evaluating
whatever you type directly in the **real lexical environment active at that
point** — e.g. if you put `(breakpoint)` inside a function body, that
function's own parameters are variables in the debug REPL, inspectable and
(via `set!`) modifiable exactly as they exist in the paused call. Type
`(continue)` (or `(exit)`, or press Ctrl-D) to resume normal execution.
`breakpoint` has to be a special form rather than a function or macro
specifically to get access to the caller's actual environment object — a
function only ever receives already-evaluated *values*, and a macro's
transformer body runs in its *own* defining environment, not the caller's.
The optional `message` argument is itself evaluated in that same caller's
environment and printed before the REPL opens — a plain string (`(breakpoint
"entering f...")`) works, but so does any expression whose *value* is worth
seeing right away (`(breakpoint (list "x=" x))`), without needing a separate
`(display ...)` call right before the breakpoint. If a debug hook is
registered, the hook is called instead of the REPL opening, with the kind
`breakpoint` and the message. See "Debugging", below, for the hook, for
`(break f)` (which stops at every call of a procedure without editing it),
and for `(abort)`.

#### backtrace
#### `(backtrace)`
Prints the chain of procedure calls in progress right now, without needing
an error — see "Verbose mode and stack traces", under "Introspection /
debugging", below. Returns `'()`.

#### pretty-print-function, pretty-print-macro
#### `(pretty-print-function name)`, `(pretty-print-macro name)`
Print the definition of the procedure or macro called `name`, one element
per line. See "Introspection / debugging", under "Built-in functions".

---

## Built-in functions

### Arithmetic

All arithmetic functions reject non-numeric arguments (including booleans,
which Python treats as a subtype of `int` but this interpreter does not)
with `LispError: not a number: ...`, except where noted.

**Arithmetic on vectors.** `+`, `-`, `*`, `/`, `quotient`, `remainder`,
`mod`, `expt`, `pow`, `min`, `max`, `abs`, `sqrt`, `log`, `exp`, `floor`,
`ceiling`, `round`, `truncate`, and the comparisons `=`, `<`, `>`, `<=`,
`>=` all work on vectors too: when an argument is a vector, the work is
done element by element, with numpy, and a single number is used with
every element. The vectors must all be the same length. A comparison gives
a *mask*, a vector of 1 (true) and 0 (false), which `vector-select`,
`vector-where`, and `table-filter` use to pick elements or rows (see
"Vector math and statistics"). Dividing a vector by zero gives infinity or
NaN rather than an error, and a missing value (NaN) stays missing.

```lisp
(define balance #(1000 2000 3000))
(* balance 0.01)               ; => #(10.0 20.0 30.0)
(- balance #(100 200 300))     ; => #(900 1800 2700)
(max (- balance 1500) 0)       ; => #(0 500 1500)  -- never below 0
(> balance 1500)               ; => #(0 1 1)
(< 1500 balance 2500)          ; => #(0 1 0)  -- a mask for "between"
(vector-select balance (> balance 1500))   ; => #(2000 3000)
(sqrt #(4 9))                  ; => #(2.0 3.0)
```

This is far faster than a Lisp loop over `vector-ref`: pricing 1,000
paths of 360 monthly cashflows takes a few hundredths of a second as
vector arithmetic, and about ten seconds as a loop. The vector math
builtins (`vector-add`, `vector<`, ...) do the same things under their
own names.

#### `(+ a b ...)`
Sum of zero or more numbers; `(+)` is `0`.

```lisp
(+ 1 2 3)                      ; => 6
(+)                            ; => 0
```

#### `(- a b ...)`
Subtracts left to right; `(- a)` (one argument) negates it. Raises
`LispError` if called with no arguments.

```lisp
(- 10 3 2)                     ; => 5   -- (10 - 3) - 2
(- 5)                          ; => -5
```

#### `(* a b ...)`
Product of zero or more numbers; `(*)` is `1`.

```lisp
(* 2 3 4)                      ; => 24
```

#### `(/ a b ...)`
Divides left to right (true/float division, not integer); `(/ a)` (one
argument) is `1/a`. Raises `LispError` if called with no arguments.

```lisp
(/ 20 2 5)                     ; => 2.0
(/ 4)                          ; => 0.25
```

#### `(quotient a b)`, `(remainder a b)`, `(mod a b)`
`quotient` divides and truncates toward zero, so `(quotient -7 2)` is `-3`,
not `-4`. `remainder` is what's left over: `a - b * (quotient a b)`, which
has the sign of `a`. `mod` is `a` modulo `b`, which has the sign of `b`.
The two differ only when `a` and `b` have different signs. Whole numbers
give exact results, however large they are. Dividing by zero is an error.

```lisp
(quotient 7 2)                 ; => 3
(quotient -7 2)                ; => -3   -- truncated toward zero
(remainder -7 2)               ; => -1   -- the sign of a
(mod -7 2)                     ; => 1    -- the sign of b
(mod 7 3)                      ; => 1
(remainder 7.5 2)              ; => 1.5
```

#### `(even? n)`, `(odd? n)`, `(zero? x)`, `(positive? x)`, `(negative? x)`
Tests of a number. `even?` and `odd?` need a whole number (`4` or
`4.0`); a negative one is even or odd as its absolute value is.

```lisp
(even? 4)                      ; => #t
(odd? -3)                      ; => #t
(zero? 0.0)                    ; => #t
(positive? -2)                 ; => #f
(negative? -2)                 ; => #t
```

#### `(gcd a b ...)`, `(lcm a b ...)`
The greatest common divisor and least common multiple of whole numbers.

```lisp
(gcd 12 18)                    ; => 6
(lcm 4 6)                      ; => 12
```

#### `(abs x)`
Absolute value.

```lisp
(abs -5)                       ; => 5
```

#### `(signum x)`
-1, 0, or 1, as `x` is negative, zero, or positive — a floating-point
number if `x` is one. For a vector, of each element.

```lisp
(signum -2.5)                  ; => -1.0
(signum 7)                     ; => 1
(signum #(-3 0 2))             ; => #(-1 0 1)
```

#### `(min a b ...)`, `(max a b ...)`
Minimum / maximum of the given arguments (at least one required). With
vectors, the smallest or largest *at each position*, so `(max v 0)`
replaces every negative element of `v` with 0, and `(apply max vectors)` is
the largest at each position of a list of vectors -- of one vector, the
vector itself. For the largest or smallest element *of* a vector, use
`vector-max` or `vector-min`.

```lisp
(min 3 1 4 1 5)                ; => 1
(max 3 1 4 1 5)                ; => 5
(max #(-1 2 -3) 0)             ; => #(0 2 0)
(vector-max #(-1 2 -3))        ; => 2
```

#### `(sqrt x)`
Square root. The square root of a negative number is an error (for a
vector, it's NaN).

```lisp
(sqrt 16)                      ; => 4.0
(sqrt #(4 9))                  ; => #(2.0 3.0)
```

#### `(expt a b)`
`a` to the power `b`, via Python's `**` — stays an exact integer for
integer inputs, e.g. `(expt 2 10)` is `1024` (an int).

```lisp
(expt 2 10)                    ; => 1024
```

#### `(pow a b)`
`a` to the power `b`, via `math.pow` — always returns a float, e.g.
`(pow 2 10)` is `1024.0`.

```lisp
(pow 2 10)                     ; => 1024.0
```

#### `(log x [base])`
Natural log of `x`, or log base `base` if given, e.g. `(log 8 2)` is `3.0`.

```lisp
(log 8 2)                      ; => 3.0
```

#### `(exp x)`
e raised to the power `x`, via `math.exp`; always a float.

```lisp
(exp 1)                        ; => 2.718281828459045
```

#### `(erf x)`
The error function, via `math.erf` — what a standard normal CDF is built
from: `N(x) = 0.5 * (1 + erf(x / sqrt(2)))`, which is `normal-cdf`, under
"Option prices", in the [library manual](lisp_library_reference.md#option-prices). For a vector, of each element.

```lisp
(erf 0)                        ; => 0.0
```

#### `pi`, `(sin x)`, `(cos x)`, `(tan x)`, `(asin x)`, `(acos x)`, `(atan y [x])`
The trigonometric functions, with angles in radians (`pi` radians is 180
degrees). `asin`, `acos`, and `atan` give an angle back. `(atan y x)`, with
two arguments, is the angle of the point (x, y) from the x axis, between
`-pi` and `pi`: unlike `(atan (/ y x))` it knows which quarter the point is
in, and works when x is 0. For a vector, of each element.

```lisp
pi                             ; => 3.141592653589793
(sin (/ pi 2))                 ; => 1.0
(cos 0)                        ; => 1.0
(atan 1 1)                     ; => 0.7853981633974483
(atan 1 -1)                    ; => 2.356194490192345
```

#### `(floor x)`, `(ceiling x)`, `(round x)`, `(truncate x)`
Standard rounding. `round` uses banker's rounding (round-half-to-even) for
exact ties, matching Python's built-in `round`. For a vector, the results
are whole numbers, stored as integers unless some elements are missing
(NaN); `vector-round` rounds to a number of decimal places.

```lisp
(floor 3.7)                    ; => 3
(ceiling 3.2)                  ; => 4
(round 2.5)                    ; => 2   -- banker's rounding: ties go to even
(round 3.5)                    ; => 4
(truncate -3.7)                ; => -3
```

#### `(sigmoid z)`
`1 / (1 + e^-z)`, the S-curve from 0 to 1, computed in a numerically stable way for very large
`|z|`: of a number, or of each number of a vector. The same logistic function `logistic-regression`/`model-predict`
use, so a formula for `nonlinear-regression` can use it too (see the [regression manual](lisp_regression_manual.md)).

```lisp
(sigmoid 0)                    ; => 0.5
(sigmoid #(0 0))               ; => #(0.5 0.5)
```

### Random numbers

`random-float`, `random-int`, `random-normal`, and `random-normal-vector` draw from a single, shared random number
generator (Python's own `random` module) — every call anywhere in a
session advances the SAME underlying sequence, so `random-seed` affects
every subsequent draw, not just calls made right after it. (This is a
separate generator from `vectors-shuffle`'s own optional `seed` argument,
which — see "Vectors" — always creates its own independent, one-off
generator rather than touching this shared one, so shuffling a vector with
an explicit seed never disturbs the sequence `random-float`/`random-int`
are on.)

#### `(random-seed [n])`
Seeds the shared generator, so every `random-float`/`random-int` call from
here on (in this session) produces a reproducible sequence — the same seed
always produces the same sequence of draws. `(random-seed)` with no
argument re-seeds unpredictably instead, from system entropy (the state
the generator is already in before this is ever called, so this is only
useful to intentionally "forget" an earlier seed mid-session). Returns
`'()`.

```lisp
(random-seed 42)
(random-float)                 ; => 0.6394267984578837
(random-seed 42)
(random-float)                 ; => 0.6394267984578837 again -- same seed, same draw
```

#### `(random-float [lo hi])`
A random float, uniformly distributed over `[lo, hi)` — default `[0, 1)`
when neither is given. Both bounds must be given together; there's no
"just `hi`, `lo` defaults to 0" shorthand.

```lisp
(random-float)                 ; => e.g. 0.256 -- somewhere in [0, 1)
(random-float 10 20)           ; => e.g. 16.4  -- somewhere in [10, 20)
```

#### `(random-int lo hi)`
A random integer, uniformly distributed over `[lo, hi]` — **inclusive of
both endpoints** (unlike `random-float`'s half-open range above), matching
Python's own `random.randint`. `lo` and `hi` must both be plain integers;
raises `LispError` if `lo > hi`.

```lisp
(random-int 1 6)                ; => one of 1, 2, 3, 4, 5, 6 -- a die roll
(random-int 0 0)                ; => 0 -- a degenerate single-value range is fine
```

#### `(random-normal [mean sd])`, `(random-normal-vector n [mean sd])`
A random number from the normal distribution (the bell curve) with this
mean and standard deviation, 0 and 1 unless given; `random-normal-vector`
makes a vector of `n` of them, which is much faster than `n` calls of
`random-normal` -- for a simulation of thousands of paths. `random-seed`
decides both. (`normal-cdf` and `normal-quantile`, in the library manual's
"Option prices", give the chance of being below a number, and the number
for a chance.)

```lisp
(random-normal)                       ; => e.g. -0.42
(random-normal 100 15)                ; => e.g. 112.3
(define shocks (random-normal-vector 10000 0 0.01))
(vector-length shocks)                ; => 10000
```

### Comparison / equality / booleans

#### `(= a b ...)`, `(< a b ...)`, `(> a b ...)`, `(<= a b ...)`, `(>= a b ...)`
Chained numeric comparisons — true only if the comparison holds between
*every* consecutive pair of arguments, e.g. `(< 1 2 3)` checks both `1<2`
and `2<3`. With 0 or 1 arguments, always `#t`. `#t` or `#f` is an error —
they aren't numbers; to test for one, use `eq?`. With a vector, the
comparison is made element by element and gives a mask, a vector of 1 and
0 (see "Arithmetic on vectors", above). To ask whether two whole vectors
are the same, use `equal?`.

```lisp
(< 1 2 3)                      ; => #t
(< 1 3 2)                      ; => #f -- 3<2 fails
(= #(1 2 3) #(1 0 3))          ; => #(1 0 1)
(= #("CA" "NY" "CA") "CA")     ; => #(1 0 1) -- text too, element by element
(equal? #(1 2 3) #(1 0 3))     ; => #f
```

#### `(not x)`
`#t` if `x` is `#f`; `#f` for everything else (including `0` and `'()`).

```lisp
(not #f)                       ; => #t
(not 0)                        ; => #f -- 0 is truthy here
```

#### `(eq? a b)`, `(equal? a b)`
Both are value equality here — this interpreter does **not** give `eq?`
Scheme's usual identity-only semantics. `(eq? '(1 2) (list 1 2))` is `#t`
here, where in most Schemes it would be `#f`. For most purposes the two are
interchangeable in this interpreter.

`equal?` compares lists element by element, in a loop, so lists of any
length can be compared, and structs slot by slot. Numbers are equal if
they have the same value, so `(equal? 1 1.0)` is `#t`. `#t` and `#f` are
equal only to themselves: Python, underneath, counts them as the numbers
1 and 0, but here `(equal? #f 0)` is `#f`. And a string is never equal to
a symbol, even one with the same name. `member`, `assoc`, `case`, and the
sequence functions (`remove`, `count`, `position`, ...) compare the same
way.

```lisp
(eq? '(1 2) (list 1 2))        ; => #t
(equal? "abc" "abc")           ; => #t
(equal? #f 0)                  ; => #f
(equal? "a" 'a)                ; => #f
(equal? '(1 #f) (list 1 #f))   ; => #t
```

#### `(boolean? x)`
`#t` only for `#t`/`#f`.

```lisp
(boolean? #t)                  ; => #t
(boolean? 0)                   ; => #f
```

#### `(number? x)`
`#t` for any `int` or `float`, explicitly excluding booleans.

```lisp
(number? 3.5)                  ; => #t
(number? #t)                   ; => #f
```

#### `(integer? x)`
`#t` for an `int` that isn't a boolean; `#f` for a float even with no
fractional part (e.g. `3.0`).

```lisp
(integer? 3)                   ; => #t
(integer? 3.0)                 ; => #f
```

#### `(string? x)`
`#t` for a string: something written as a `"..."` literal, or returned by
a function that returns a string. A single character, as `string->list`
gives, is a string of one character. A symbol is not a string.

```lisp
(string? "hi")                 ; => #t
(string? 'hi)                  ; => #f
(string? (car (string->list "hi")))   ; => #t
```

#### `(symbol? x)`
`#t` for a symbol (an identifier like `foo` or `list->vector`) — also `#t`
for a keyword (`:name`), since a keyword is a kind of symbol here, same as
Common Lisp.

```lisp
(symbol? 'foo)                 ; => #t
(symbol? :foo)                 ; => #t -- keywords are symbols too
```

#### `(keyword? x)`
`#t` only for a keyword (`:name`) — narrower than `symbol?`.

```lisp
(keyword? :foo)                ; => #t
(keyword? 'foo)                ; => #f
```

#### `(procedure? x)`
`#t` for anything callable — a built-in procedure or a user-defined one
made with `lambda`/`define`. **`#f` for a macro** — a macro isn't callable
the way a procedure is (it must be invoked in operator position to expand,
not passed around as a value and applied).

```lisp
(procedure? car)               ; => #t
(procedure? (lambda (x) x))    ; => #t
```

#### `(pair? x)`
`#t` for a cons cell — including an *improper* (dotted) pair like
`(1 . 2)`, which isn't a proper list.

```lisp
(pair? (cons 1 2))             ; => #t
(pair? '())                    ; => #f
```

#### `(list? x)`
`#t` if `x` is a list: `'()`, or pairs whose last `cdr` is `'()`. A dotted
pair such as `(1 . 2)` isn't one (`pair?` is `#t` for it), and nor is a
list made into a circle with `set-cdr!`.

```lisp
(list? '(1 2 3))               ; => #t
(list? '())                    ; => #t
(list? (cons 1 2))             ; => #f -- (1 . 2) is a pair, not a list
```

#### `(null? x)`
`#t` only for `'()`.

```lisp
(null? '())                    ; => #t
(null? (list))                 ; => #t
```

#### `(vector? x)`
`#t` for a vector (built with `vector`/`make-vector` or `#(...)`).

```lisp
(vector? #(1 2))               ; => #t
```

#### `(date? x)`
`#t` for a date value (built with `date` or `date-add-days`).

```lisp
(date? (date 2024 1 1))        ; => #t
```

#### `(model? x)`
`#t` for any fitted regression model — see "Using a model", in the [regression manual](lisp_regression_manual.md#using-a-model).

#### `(struct? x)`
`#t` for an instance of any `defstruct`-defined type — see "Structs",
below.

#### `(sqlite-connection? x)`, `(sqlite-cursor? x)`
`#t` for a connection returned by `sqlite-open`, or a cursor returned by
`sqlite-execute`, respectively — see "SQLite", in the [library manual](lisp_library_reference.md#sqlite).

#### `(typep x type)`
`#t` if `x` is of the type named by the symbol `type`: `t` (anything),
`number`, `integer`, `float`, `string`, `symbol` (not a keyword),
`keyword`, `boolean`, `null` (`'()`), `pair` (or `cons`), `list` (`'()` or
a pair), `vector`, `date`, `hash-table`, `procedure` (or `function`),
`generator`, `struct`, or the name of a struct type -- an instance of it, or of a type
that includes it. `typecase` uses it.

```lisp
(typep 3 'integer)        ; => #t
(typep 3 'float)          ; => #f
(typep '() 'list)         ; => #t
(typep :k 'symbol)        ; => #f
```

### Pairs and lists

#### `(cons a b)`
Builds and returns a new pair with `car = a`, `cdr = b`.

```lisp
(cons 1 2)                     ; => (1 . 2)
(cons 1 (cons 2 '()))          ; => (1 2) -- built by hand, same as (list 1 2)
```

#### `(car p)`, `(cdr p)`
First element / rest of a pair. Raises `LispError: car/cdr: not a pair:
...` if `p` isn't a pair (e.g. calling on `'()`).

```lisp
(car (cons 1 2))               ; => 1
(cdr (cons 1 2))               ; => 2
(car (list 10 20 30))          ; => 10
(cdr (list 10 20 30))          ; => (20 30)
```

#### `(cadr x)`, `(caar x)`, `(cddr x)`, ... `(cddddr x)`
`car` and `cdr` combined, as in Common Lisp: the letters between `c` and
`r` say which to take, read right to left, so `(cadr x)` is
`(car (cdr x))` — the second element of a list — and `(caddr x)` is the
third. Every combination of two to four `a`s and `d`s exists. Asking for a
part that isn't there is an error that says so.

```lisp
(cadr '(1 2 3))                ; => 2
(caddr '(1 2 3))               ; => 3
(cddr '(1 2 3))                ; => (3)
(caar '((a b) c))              ; => a
(map cadr '((x 1) (y 2)))      ; => (1 2)
```

#### `(first l)`, `(second l)`, `(third l)`, `(fourth l)`, `(rest l)`
The first to fourth elements of a list, and the list without its first
element: the same as `car`, `cadr`, `caddr`, `cadddr`, and `cdr`, with
names that say what they are.

```lisp
(second '(a b c))              ; => b
(rest '(a b c))                ; => (b c)
```

#### `(set-car! p x)`, `(set-cdr! p x)`
Change a pair in place: `set-car!` replaces its car (for a list, the first
element) with `x`, and `set-cdr!` replaces its cdr (for a list, the rest of
the list). Both return `'()`. `p` must be a pair, so `'()` is an error.

```lisp
(define lst (list 1 2 3))
(set-car! lst 'a)
lst                            ; => (a 2 3)
(set-cdr! (cdr lst) (list 'x 'y))
lst                            ; => (a 2 x y)
```

The pair itself is changed, not a copy, so every variable and list that
shares it sees the change:

```lisp
(define a (list 1 2))
(define b a)                   ; b is the same list as a, not a copy
(set-car! a 9)
b                              ; => (9 2)
```

Three cautions:

- **Don't change a quoted list.** `'(1 2 3)` written in a function is
  part of that function's code. Change it with `set-car!`, and the
  function returns the changed list from then on. Build a list you'll
  change with `list` or `cons`.
- **Don't make a cycle.** `(set-cdr! p p)`, or any change that makes a
  list lead back into itself, gives a list with no end. Printing it,
  `length`, `equal?`, or anything else that walks to the end of it, runs
  forever.
- **Most code doesn't need these.** `map`, `filter`, `append`, and
  `reverse` build new lists and leave the old ones unchanged, which is
  usually easier to follow.

#### `(list a b ...)`
Builds a proper list from its arguments (zero or more).

```lisp
(list 1 2 3)                   ; => (1 2 3)
```

**Lists, vectors, and strings.** `length`, `reverse`, `append`, `map`,
`filter`, `reduce`, `apply`, and `sort` also work on vectors, and
`length`, `reverse`, and `append` on strings; each gives back the same kind
of thing it was given. The functions that only make sense for a list —
`car`, `list-ref`, `member`, `assoc`, and the rest — say so when given
anything else, rather than treating it as an empty list:
`(member 2 #(1 2))` is the error `member: expected a list, got #(1 2)`.

#### `(append l1 l2 ... ln)`
Concatenates any number of lists (all but the last are copied; the last is
reused as-is for the tail, and can be any value, as in Common Lisp).
`(append)` returns `'()`. Given only vectors, joins them into a new
vector; given only strings, into a new string.

```lisp
(append (list 1 2) (list 3 4)) ; => (1 2 3 4)
(append #(1 2) #(3))           ; => #(1 2 3)
(append "ab" "cd")             ; => "abcd"
```

#### `(reverse l)`
Returns a new list with `l`'s elements in reverse order — or, for a vector
or a string, a new vector or string.

```lisp
(reverse (list 1 2 3))         ; => (3 2 1)
(reverse #(1 2 3))             ; => #(3 2 1)
(reverse "abc")                ; => "cba"
```

#### `(length l)`
Number of elements in a proper list or a vector, or the number of
characters in a string. Anything else, including a dotted list such as
`(1 2 . 3)`, is an error.

```lisp
(length (list 1 2 3))          ; => 3
(length #(1 2 3))              ; => 3
(length "abcd")                ; => 4
```

#### `(list-ref l n)`, `(nth n l)`
The `n`-th element (0-based). Raises `LispError: list-ref: index N out of
range (0..M)` if `n` is out of bounds. `nth` is Common Lisp's name for it,
with the arguments the other way around. (For a vector, use `vector-ref`.)

```lisp
(list-ref (list 10 20 30) 1)   ; => 20
(nth 1 (list 10 20 30))        ; => 20
```

#### `(list-tail l n)`
The sublist of `l` starting at position `n` (0-based) — i.e. `l` with its
first `n` elements dropped: `l`'s own pairs, not a copy. `(list-tail l 0)` is `l` itself;
`(list-tail l (length l))` is `'()`. Raises `LispError` if `n` is out of
range.

```lisp
(list-tail (list 1 2 3 4 5) 2) ; => (3 4 5)
```

#### `(last l [n])`, `(butlast l [n])`
As in Common Lisp: `last` is the end of the list — its last `n` elements
(1 unless given), as a list, so `(car (last l))` is the last element.
`butlast` is a new list of all but the last `n` elements.

```lisp
(last (list 1 2 3))            ; => (3)
(car (last (list 1 2 3)))      ; => 3
(last (list 1 2 3) 2)          ; => (2 3)
(butlast (list 1 2 3))         ; => (1 2)
```

#### `(assoc key alist)`
Searches `alist` — a list of `(key . value)` **pairs**, built with `cons`,
e.g. `(list (cons 'a 1) (cons 'b 2))` — for an entry whose key is `equal?`
to `key`. Returns the matching `(key . value)` pair (so its value is
`(cdr (assoc key alist))`), or `#f` — not `'()`, which is truthy here,
same as Scheme — if none match.

```lisp
(define al (list (cons 'a 1) (cons 'b 2)))
(assoc 'b al)                  ; => (b . 2)
(cdr (assoc 'b al))            ; => 2
(assoc 'z al)                  ; => #f
```

#### `(member x l)`
The sublist of `l` starting at the first element `equal?` to `x` — `l`'s
own pairs, not a copy — or `#f` (not `'()`, same reasoning as `assoc`) if
none match.

```lisp
(member 3 (list 1 2 3 4 5))    ; => (3 4 5)
(member 99 (list 1 2 3))       ; => #f
```

#### `(map f l ...)`
Applies `f` to each element of `l` in order, returning a new list of the
results. For a vector, returns a new vector (as `vector-map` does). Given
several lists (or several vectors), `f` gets one element from each, in
step, and the result stops at the end of the shortest. For arithmetic on
every element, `(* v 2)` is simpler and much faster than
`(map (lambda (x) (* x 2)) v)`.

```lisp
(map (lambda (x) (* x x)) (list 1 2 3))    ; => (1 4 9)
(map (lambda (x) (* x x)) #(1 2 3))        ; => #(1 4 9)
(map + (list 1 2 3) (list 10 20))          ; => (11 22)
(map list (list 1 2) (list 'a 'b))         ; => ((1 a) (2 b))
```

#### `(filter f l)`
Returns a new list of just the elements of `l` for which `(f x)` is true —
or, for a vector, a new vector.

```lisp
(filter (lambda (x) (> x 2)) (list 1 2 3 4))   ; => (3 4)
(filter (lambda (x) (> x 2)) #(1 2 3 4))       ; => #(3 4)
```

#### `(sort seq [key] [:descending #t])`
Returns a NEW list or vector with `seq`'s elements in ascending order (or, with `:descending #t`, descending order);
`seq` itself is unchanged. The sort is stable (elements that compare equal
keep their original order). A vector of numbers is sorted with numpy, so
even millions of elements sort in a fraction of a second.

`key`, if given, is a procedure of one argument that returns what to
compare for each element — a number or string, anything `<` can compare —
so the elements themselves can be anything. Without `key`, the elements
themselves are compared. The key is not a comparison, as it is in Scheme and
Common Lisp: `(sort xs <)` is an error that says so (otherwise `(< x)`, which
is always `#t`, would make every element look the same, and the list would come
back as it was). For descending order, `:descending #t`, which keeps equal elements in their
original order too, and works for strings and dates, whose opposite a key can't give.
Raises an error if two elements (or keys) can't be compared, e.g. a number and a string.

```lisp
(sort (list 3 1 2))                                  ; => (1 2 3)
(sort (vector 3 1 2.5))                              ; => #(1.0 2.5 3.0)
(sort (list "pear" "apple" "fig"))                   ; => ("apple" "fig" "pear")
(sort (list (list "b" 2) (list "a" 3) (list "c" 1))
      (lambda (row) (car (cdr row))))                ; => (("c" 1) ("b" 2) ("a" 3))
(sort (list "pear" "apple" "fig") :descending #t)    ; => ("pear" "fig" "apple")
(sort (list (list "b" 2) (list "a" 3) (list "c" 1))
      (lambda (row) (car (cdr row))) :descending #t) ; => (("a" 3) ("b" 2) ("c" 1))
```

#### `(reduce f l [init])`
Left fold, over a list or a vector. With `init` given, starts the
accumulator there and folds `f` over every element of `l`; without it,
uses `l`'s first element as the initial accumulator and folds over the rest
(an empty `l` with no `init` has no first element to start from, and raises
an error).

```lisp
(reduce + (list 1 2 3 4))      ; => 10
(reduce + (list 1 2 3 4) 100)  ; => 110
(reduce max #(3 9 4))          ; => 9
```

The functions below are Common Lisp's. Each takes a list or a vector
(`seq`), and those that return a sequence return the same kind. Elements
are compared with `equal?`.

#### `(remove item seq)`, `(remove-if f seq)`
`seq` without the elements equal to `item`; and without the elements `x`
for which `(f x)` is true — the opposite of `filter`.

```lisp
(remove 2 (list 1 2 3 2))       ; => (1 3)
(remove-if odd? #(1 2 3 4))     ; => #(2 4)
```

#### `(count item seq)`, `(count-if f seq)`
How many elements are equal to `item`; how many make `(f x)` true.

```lisp
(count "CA" (list "CA" "NY" "CA"))   ; => 2
(count-if even? #(1 2 4))            ; => 2
```

#### `(find-if f seq)`, `(position item seq)`, `(position-if f seq)`
The first element `x` for which `(f x)` is true; the index (from 0) of the
first element equal to `item`; the index of the first for which `(f x)` is
true. Each is `#f` if there's none.

```lisp
(find-if even? (list 1 4 6))         ; => 4
(position 'c (list 'a 'b 'c))        ; => 2
(position-if string? (list 1 "a"))   ; => 1
(position 9 (list 1 2))              ; => #f
```

#### `(some f seq ...)`, `(every f seq ...)`
Whether `(f x)` is true for some element: the first true value it returns,
or `#f`. Whether it's true for every element: `#t` or `#f` (`#t` for no
elements). Given several sequences, `f` takes an element of each, in step,
as with `map`.

```lisp
(some (lambda (x) (and (> x 2) (* x 10))) (list 1 3 5))   ; => 30
(every odd? (list 1 3 5))                                 ; => #t
(some = (list 1 2) (list 3 2))                            ; => #t
```

#### `(remove-duplicates seq)`
`seq` with each element once, where it first appears.

```lisp
(remove-duplicates (list "CA" "NY" "CA" "TX"))   ; => ("CA" "NY" "TX")
```

#### `(union a b)`, `(intersection a b)`, `(set-difference a b)`
The elements in `a` or `b`; in both; in `a` but not `b`. Each element is
there once, in the order it first appears (in `a`, then `b`).

```lisp
(union (list 1 2) (list 2 3))              ; => (1 2 3)
(intersection (list 1 2 3) (list 3 2 5))   ; => (2 3)
(set-difference (list 1 2 3) (list 2))     ; => (1 3)
```

#### `(append-map f seq ...)`
The lists `(f x)` returns, for each element `x`, appended into one.

```lisp
(append-map (lambda (x) (list x x)) (list 1 2))   ; => (1 1 2 2)
```

#### `(for-each f seq ...)`
Calls `(f x)` for each element, for what it does; returns `'()`. (`dolist`
does the same with the body written in place.) A `seq` can also be a
generator, which is asked for each value when `f` is ready for it.

```lisp
(for-each print (list "a" "b"))   ; prints a, then b
```

#### `(iota count [start step])`
A list of `count` numbers, from `start` (0 unless given) by `step` (1
unless given).

```lisp
(iota 4)                        ; => (0 1 2 3)
(iota 3 1)                      ; => (1 2 3)
(iota 3 0 5)                    ; => (0 5 10)
```

#### `(apply f arg1 arg2 ... args)`
Calls `f` with `arg1`, `arg2`, ... as individual leading arguments,
followed by the *elements* of the final argument `args` (a list).
`(apply f lst)` — no leading arguments — is the common case: spreading a
list (or a vector) into positional arguments, e.g. `(apply + (list 1 2 3))` is `6`, and
`(apply + 1 2 (list 3 4 5))` is `15`. Requires at least 2 arguments total
(`f` and one list).

```lisp
(apply + (list 1 2 3))         ; => 6
(apply + 1 2 (list 3 4 5))     ; => 15
```

#### `(funcall f arg...)`, `(mapcar f list...)`
Common Lisp's names: `(funcall f 1 2)` is `(f 1 2)`, and `mapcar` is `map`.

```lisp
(funcall + 1 2)                     ; => 3
(mapcar + '(1 2) '(10 20))          ; => (11 22)
```

### Hash tables

A mutable table for fast key lookup — reach for this instead of an `assoc`
list once you're doing many lookups against the same data, since `assoc`
is a linear scan and this isn't. Keys may be any *immutable* value: a
number, string, symbol, keyword, or date — not a list, vector, or struct
(none of those can be a Python `dict` key either, for the same underlying
reason: nothing stops them being mutated after insertion, which would
silently corrupt the table), and not `#t` or `#f` (which Python would
treat as the keys 1 and 0). A hash table can't be a key either. Using one anyway is an error.
A string and a symbol are different keys, even with the same letters, as they
aren't `equal?`: `"a"` and `'a` are two entries.

**A hash table prints with every key and value**, as `#H(` and its entries, each `(key . value)` as `hash-table->alist` gives it, in the
order they were added, and `)`: `#H(("apples" . 3) (rates 0.01 0.02))` (an entry whose value is a list prints as that list with the key
in front of it, as any pair does). Written so, in a program or in text that `read-from-string` reads, it is a hash table with those
entries, whose keys and values are data, not evaluated, as in a `#S(...)`; so a hash table can be written to a file with
`write-to-string`, and read back. Two hash tables are `equal?` if they have the same keys, each with values that are `equal?`, as two
structs are if their slots are. As the value of a notebook cell, a hash table shows its first 100 entries, and how many more it has.
In a program, a `#H(...)` is one hash table, made when the form it is in is evaluated: a function with one in it returns that same table
every time, so use `make-hash-table` for a new one each time.

```lisp
(define stock (make-hash-table))
(hash-table-set! stock "apples" 3)
(hash-table-set! stock 'rates '(0.01 0.02))
stock                                                         ; => #H(("apples" . 3) (rates 0.01 0.02))
(hash-table-ref #H(("a" . 1) ("b" . 2)) "b")                  ; => 2
(equal? stock (read-from-string (write-to-string stock)))     ; => #t
```

#### `(make-hash-table)`
Returns a new, empty hash table.

```lisp
(define h (make-hash-table))
```

#### `(hash-table-set! h key value)`
Sets `key`'s value in `h`, inserting it if new, overwriting it otherwise.
Returns `'()`.

```lisp
(hash-table-set! h 'name "Ada")
```

#### `(hash-table-ref h key [default])`
The value stored under `key`, or `default` if given and `key` isn't
present, or `#f` otherwise — not `'()`; see `assoc`'s docstring under
"Pairs and lists" for why. Since a stored value can itself legitimately be
`#f`, use `hash-table-has?` (not this) when you need to tell "no such key"
apart from "the key maps to `#f`".

```lisp
(hash-table-ref h 'name)               ; => "Ada"
(hash-table-ref h 'missing)            ; => #f
(hash-table-ref h 'missing "nobody")   ; => "nobody"
```

#### `(hash-table-has? h key)`
`#t` if `key` is present in `h` (regardless of its value).

```lisp
(hash-table-set! h 'flag #f)
(hash-table-has? h 'flag)      ; => #t  -- present, even though its value is #f
```

#### `(hash-table-remove! h key)`
Removes `key` from `h` if present; a no-op (not an error) if it wasn't
there. Returns `'()`.

#### `(hash-table-count h)`
The number of entries in `h`.

#### `(hash-table-keys h)`, `(hash-table-values h)`
A list of every key, or every value, in `h` (insertion order — the same
order Python's own `dict` iterates in).

#### `(hash-table->alist h)`
Every entry in `h` as a list of `(key . value)` pairs, ready for `assoc`.

```lisp
(hash-table->alist h)          ; => ((name . "Ada") (flag . #f))
```

#### `(hash-table-for-each f h)`
Calls `(f key value)` once for every entry in `h`, for side effects
(building a report, summing values, ...); returns `'()`.

```lisp
(define counts (make-hash-table))
(hash-table-set! counts 'apples 3)
(hash-table-set! counts 'pears 4)
(define total 0)
(hash-table-for-each (lambda (k v) (set! total (+ total v))) counts)
total                          ; => 7
```

#### `(hash-table-copy h)`
A new hash table with `h`'s keys and values; changing one doesn't change
the other. (The values themselves aren't copied.)

#### `(hash-table-update! h key f [default])`
Sets `key`'s value to `(f value)`, where `value` is its value now — or
`default` if it has none (an error, without a default). Returns the new
value. The way to count things:

```lisp
(define counts (make-hash-table))
(dolist (state (list "CA" "NY" "CA"))
  (hash-table-update! counts state (lambda (n) (+ n 1)) 0))
(hash-table-ref counts "CA")                                   ; => 2
(hash-table-update! counts "NY" (lambda (n) (* n 10)))         ; => 10
```

### Strings

#### `(string-append s1 s2 ...)`
Concatenates zero or more strings.

```lisp
(string-append "foo" "bar")    ; => "foobar"
```

#### `(string-length s)`
Character count.

```lisp
(string-length "hello")        ; => 5
```

#### `(substring s start [end])`
`s` from index `start` up to (not including) `end`, which defaults to the
end of the string. Out-of-range indices are silently clamped, like a
Python slice — not an error.

```lisp
(substring "hello world" 0 5)  ; => "hello"
(substring "hello" 2)          ; => "llo"
```

#### `(string=? a b)`, `(string<? a b)`, `(string>? a b)`
Two-argument lexicographic comparison (not chained/variadic like the
numeric comparisons).

```lisp
(string=? "abc" "abc")         ; => #t
(string<? "abc" "abd")         ; => #t
```

#### `(string->number s)`
Parses `s` as a whole number if it is one, otherwise as a floating-point
number (`"3.14"`, `"1e6"`). Spaces around it are ignored. An error if `s`
isn't a number: `string->number: "abc" isn't a number`.

```lisp
(string->number "3.14")        ; => 3.14
(string->number "42")          ; => 42
```

#### `(number->string n)`
Converts a number to its display string, e.g. `3` → `"3"`, `3.0` →
`"3.0"`.

```lisp
(number->string 3)             ; => "3"
```

#### `(string->list s)`, `(list->string l)`
Convert between a string and a list of its individual characters, each a
string of one character.

```lisp
(string->list "ab")            ; => ("a" "b")
(list->string (string->list "ab"))   ; => "ab"
```

#### `(string-upcase s)`, `(string-downcase s)`
Case conversion.

```lisp
(string-upcase "hi")           ; => "HI"
(string-downcase "HI")         ; => "hi"
```

#### `(string->symbol s)`, `(symbol->string sym)`, `(string->keyword s)`
Convert between a string and a symbol. `string->keyword` makes the
keyword of a name, with or without its colon: for a call whose keyword
arguments are known only when the program runs, made with `apply`.

```lisp
(string->symbol "foo")         ; => foo
(symbol->string 'foo)          ; => "foo"
(string->keyword "rate")       ; => :rate
(apply f (list 1 (string->keyword "rate") 0.05))     ; (f 1 :rate 0.05)
```

#### `(string c1 c2 ...)`
Builds a string by concatenating its arguments (typically single
characters from `string->list`) — the same operation as `string-append`.

```lisp
(string "a" "b" "c")           ; => "abc"
```

#### `(string-search haystack needle [start])`
The index of the first occurrence of `needle` in `haystack`, at or after
`start` (default `0`), or `#f` if there isn't one — not `-1`, and not
`'()` (which, like Scheme's, is truthy here — only `#f` is false), so a
match right at the very start (`0`) still tests true.

```lisp
(string-search "hello world" "world")   ; => 6
(string-search "hello world" "xyz")     ; => #f
(define s "hello world")
(if (string-search s "xyz") "found" "not found")   ; => "not found"
```

#### `(string-contains? s sub)`
`#t` if `sub` occurs anywhere in `s`.

```lisp
(string-contains? "hello world" "wor")  ; => #t
```

#### `(string-starts-with? s prefix)`, `(string-ends-with? s suffix)`
`#t` if `s` begins with `prefix`, or ends with `suffix`.

```lisp
(string-starts-with? "SPY 251017C" "SPY")    ; => #t
(string-ends-with? "report.csv" ".csv")      ; => #t
```

#### `(string-split s [sep])`
`s` split into a list of pieces. With `sep` (an exact substring, not a
single character necessarily): splits on every occurrence, so consecutive
separators produce an empty piece between them. Without `sep`: splits on
runs of whitespace instead, with no empty pieces — for tokenizing
free-form text.

```lisp
(string-split "a,b,,c" ",")     ; => ("a" "b" "" "c")
(string-split "  foo  bar ")    ; => ("foo" "bar")
```

#### `(string-replace s old new)`
`s` with every occurrence of `old` replaced by `new`.

```lisp
(string-replace "foo bar foo" "foo" "X")   ; => "X bar X"
```

#### `(string-trim s)`
`s` with leading and trailing whitespace stripped.

```lisp
(string-trim "  hi  ")         ; => "hi"
```

#### `(string-join items [separator])`
The strings in a list or vector joined into one, with `separator` (a
space, unless given) between them. An item that isn't a string is joined
as `display` shows it, so a list of symbols makes a sentence.

```lisp
(string-join (list "a" "b" "c") ", ")   ; => "a, b, c"
(string-join '(i am 42))                ; => "i am 42"
```

### Regular expressions

(In `lisp_regex.py`.) Searching, matching, replacing, and splitting text
with regular expressions — a thin layer over Python's `re` module, so the
patterns are Python's (see https://docs.python.org/3/library/re.html). A
backslash in a pattern can be written as it is: `"\d+"` is the pattern
`\d+` (one or more digits). Flags go at the start of the pattern: `(?i)`
to ignore case, `(?m)` for `^` and `$` to match at every line.

A **match** is a list: the text that matched, then the text of each group
(each part of the pattern in parentheses), or `'()` for a group that took
no part in the match. No match is `#f`, so a search can be the test of an
`if`.

#### `(regex-search pattern s)`
The first match of `pattern` anywhere in `s`.

```lisp
(regex-search "(\d+)-(\d+)" "pages 12-34 and 56-78")   ; => ("12-34" "12" "34")
(regex-search "x(y)?z" "xz")                            ; => ("xz" ())
(regex-search "\d+" "no digits")                        ; => #f
(regex-search "(?i)hello" "Say HELLO")                  ; => ("HELLO")
```

#### `(regex-match pattern s)`
A match of `pattern` against the whole of `s`, or `#f` — to check that a
string has a form, such as a date.

```lisp
(regex-match "\d{4}-\d{2}-\d{2}" "2026-09-29")          ; => ("2026-09-29")
(regex-match "\d+" "12a")                               ; => #f
```

#### `(regex-find-all pattern s)`
Every match, as a list: the matched texts if the pattern has no groups;
the text of the group, if it has one; or a list of the groups' texts for
each match, if it has several.

```lisp
(regex-find-all "\d+" "a1 b22 c333")                    ; => ("1" "22" "333")
(regex-find-all "(\w)(\d)" "a1 b2")                     ; => (("a" "1") ("b" "2"))
```

#### `(regex-replace pattern s replacement [count])`
`s` with each match of `pattern` replaced — only the first `count`, if
given. The replacement is a string, in which `\1` stands for what the first
group matched (and so on); or a procedure, which is given the match (a
list, as `regex-search` returns) and returns what to put in its place.

```lisp
(regex-replace "\s+" "too   many    spaces" " ")         ; => "too many spaces"
(regex-replace "(\w+)@(\w+)" "joe@example" "\2 at \1")  ; => "example at joe"
(regex-replace "\d+" "a1 b22" (lambda (m) (* 2 (string->number (car m)))))   ; => "a2 b44"
```

#### `(regex-split pattern s)`
The pieces of `s` between the matches of `pattern`.

```lisp
(regex-split "[,;]\s*" "a, b;c")                         ; => ("a" "b" "c")
```

#### `(regex-quote s)`
`s` with every character that has a special meaning in a pattern
backslashed, so a pattern made from it matches `s` exactly — for text
that comes from data.

```lisp
(regex-search (regex-quote "3.5+x") "y = 3.5+x")         ; => ("3.5+x")
```

### Formatting numbers and text

`format` builds a line of text, such as a report row, a log message, or a file
name, with numbers rounded to a set number of decimals, grouped with
commas, and lined up in fixed-width fields. It fills each `{}` placeholder
in a template string with the next argument:

```lisp
(format "{} loans, {:,.2f} total balance" 42 12345678.9)   ; => "42 loans, 12,345,678.90 total balance"
```

**Format specs.** The text after the colon in `{:spec}` is a **format
spec**: how to lay out that value. It's the spec language of Python's
`format()`, and the same one `display-table`'s formats use (see
"Displaying tables"). A spec is made of these parts, each optional, in
this order:

| Part | Meaning | Spec | Value | Result |
|---|---|---|---|---|
| fill and alignment | `<` left, `^` center, or `>` right in the field, optionally after a fill character (default: a space) | `*^9` | `"mid"` | `"***mid***"` |
| sign | `+` puts a `+` on positive numbers | `+.1f` | `3.14` | `"+3.1"` |
| `0` | pad a number with zeros, not spaces | `05d` | `42` | `"00042"` |
| width | the field's width, in characters | `>8` | `"CA"` | `"      CA"` |
| `,` | group the thousands with commas | `,` | `1234567` | `"1,234,567"` |
| `.N` | for a number (with `f` or `%`), the number of decimals; for text, the most characters to keep | `.2f` | `6.256` | `"6.26"` |
| type | `f` fixed decimals, `%` a percentage (× 100, followed by `%`), `d` a whole number, `e` scientific notation | `.2%` | `0.0525` | `"5.25%"` |

So `>12,.2f` means "right-justified in 12 characters, with commas and 2
decimals", and `<20` means "left-justified in 20 characters". Things to
know:

- With a width but no alignment, numbers are right-justified and text is
  left-justified, which is usually what a table wants.
- A value longer than its field isn't cut off; the field just grows. For
  text, `.N` cuts it to `N` characters (`<8.3` of `"abcdef"` is
  `"abc     "`).
- Rounding is to the nearest value; a tie goes to the even digit, as with
  `round`: `{:.1f}` of `6.25` is `"6.2"`. This rarely comes up, because
  most decimals (like `6.35`) aren't stored exactly, so they're not a
  true tie.
- `d` needs a whole number; to round a fraction to a whole number, use
  `.0f`. Number-only parts (`f`, `%`, `d`, `,`, `.N` with a type) on text
  are an error.
- A value that isn't a number (a string, date, symbol, list, `#t`, ...)
  is laid out as its display text, as `display` would show it, so the
  width and alignment parts work on it. `nan` is written `nan`.

#### `(format template arg...)`
`template` with each `{}` replaced by the next argument's display text,
and each `{:spec}` by the next argument laid out by `spec`. There must be
exactly one argument per placeholder. For a literal `{` or `}`, write
`{{` or `}}`. Returns the string; show it with `display`.

```lisp
(format "{:,.2f}" 1234567.891)                               ; => "1,234,567.89"
(format "[{:<8}] [{:^8}] [{:>8}]" "CA" "NY" "TX")            ; => "[CA      ] [   NY   ] [      TX]"
(format "[{:>10,.2f}]" 1234.5)                               ; => "[  1,234.50]"
(format "WAC {:.3f}%, as of {}" 6.2604165 (date 2023 1 1))   ; => "WAC 6.260%, as of 2023-01-01"
(format "{:.2%}" 0.0525)                                     ; => "5.25%"
(format "{:+.1f} {:05d} {:*^9}" 3.14159 42 "mid")            ; => "+3.1 00042 ***mid***"
(format "{{}} is a placeholder")                              ; => "{} is a placeholder"
(format "{} {}" 1)          ; an error: two placeholders, one argument
(format "{:.2f}" "CA")      ; an error: .2f is for numbers
```

A small report, one `format` per line (`apply` passes each row's
elements as the arguments):

```lisp
(define rows (list (list "CA" 1234567.5 6.25)
                   (list "NY" 987654.25 5.875)
                   (list "TX" 45000 7.1)))
(display (format "{:<6}{:>15}{:>8}\n" "State" "Balance" "WAC"))
(dolist (r rows)
  (display (apply format "{:<6}{:>15,.2f}{:>8.3f}\n" r)))
```

prints

```
State         Balance     WAC
CA       1,234,567.50   6.250
NY         987,654.25   5.875
TX          45,000.00   7.100
```

#### `(format-value x [spec])`
One value as a string, laid out by `spec`, or as its display text if
there's no spec. `(format-value x ",.2f")` is the same as
`(format "{:,.2f}" x)`. It's handy when the spec is worked out as the
program runs, such as a width chosen from the data:

```lisp
(format-value 1234567.891 ",.2f")          ; => "1,234,567.89"
(format-value "abcdef" "<8.3")             ; => "abc     "
(define width 10)
(format-value "CA" (format ">{}" width))   ; => "        CA"
```

#### Format specs in templates: `{{name:spec}}`
`template.lsp`'s `template-render` (see its header comment, and "SQLite", in the [library manual](lisp_library_reference.md#sqlite),
below) takes the same specs. `{{name}}` inserts the value bound to `name`,
and `{{name:spec}}` inserts it laid out by `spec`. Everything after the
colon is the spec, exactly as written.

```lisp
(load "template.lsp")
(template-render "Pool {{pool}}: {{loans:,}} loans, balance {{upb:,.2f}}, WAC {{wac:.3f}}%"
                 (template-bindings (pool "P1") (loans 1204) (upb 245678901.5) (wac 6.2604)))
; => "Pool P1: 1,204 loans, balance 245,678,901.50, WAC 6.260%"
```

In `template-render-sql`, a spec is an error: there, `{{name}}` becomes a
`?` parameter, and the value goes to SQLite as it is, not as text.

### Vectors

Vectors are fixed-size and mutable, holding numbers, strings, and/or dates
(not lists or booleans) — an attempt to put anything else in one raises
`LispError: not a number, string, or date: ...`. `vector-ref` and
`vector-set!` check their index: it must be a whole number from 0 to the
length minus 1, or it's an error such as
`vector-ref: index 5 is out of range -- the vector has 3 elements`.

This section covers making, reading, and changing vectors. Arithmetic,
comparisons, statistics, and time-series functions on whole vectors are in
the next section, "Vector math and statistics"; a vector of numbers with a
value missing holds NaN there (written `nan`).

**Memory: vectors are backed by numpy, not a Python list.** This matters
once a vector reaches into the millions of elements — e.g. a large
loan-level dataset pulled in via `sqlite-query`, or a big Monte-Carlo path
array — where it's the difference between a couple of GB and a couple
dozen. A plain Python list of numbers costs ~32 bytes per element (an
8-byte pointer plus a 24-byte float/int object); a packed numpy array costs
as little as 1 byte per element, depending on what's actually in it:

| What the vector holds | dtype | bytes/element | vs. a Python list |
|---|---|---|---|
| Only the integers 0 and/or 1 (a flag column) | `int8` | 1 | 32x smaller |
| Plain integers, not all 0/1 | `int64` (`int32` in single precision) | 8 (4) | 4x (8x) smaller |
| At least one non-integer number | `float64` (`float32` in single precision) | 8 (4) | 4x (8x) smaller |
| Any string or date (text or date columns, or a mix) | `object` | ~32 | no change |

A vector's dtype is picked automatically the moment it's built, from
whatever's actually in it — nothing to configure at the Lisp level. It can
also *widen* later: `vector-set!`/`vector-fill!` will transparently
upgrade a vector's dtype in place if you write in a value its current
dtype can't hold exactly (e.g. writing `50000` into a vector that's so far
only ever held `0`/`1`, or writing a date into a numeric vector) — this
comes up naturally with `column_engine.lsp`'s `calculate-all`, which
pre-allocates a column with `(make-vector n initial-value)` and fills it in
row by row, long before the real range of values it'll end up holding is
known.

**Precision: double by default, single on request.** A `float64` element carries about 15 significant decimal digits: the cents
of a balance in the billions, and an update in place, such as `vector-increment!` on a running balance, that doesn't lose
anything it can see. A `float32` element carries about 7 — a dollar figure under $1,000,000 to the cent, but not a
figure in the tens of millions — at half the memory, which is what a very large table of loans or of prices wants. Vectors are made in
**double precision** unless you ask for **single**:

```lisp
(vector-precision)                         ; => double
(set-vector-precision! 'single)            ; => double   -- it says what it was
(vector-precision)                         ; => single
(set-vector-precision! 'double)
(with-vector-precision 'single             ; the body's vectors are single; afterwards it is as it was
  (vector 1.5 2.5))
```

`set-vector-precision!` changes the vectors made from then on, and returns the precision that was in force, to put back;
`with-vector-precision` does that for a body, and puts it back however the body ends. A vector keeps the precision it was made
with, so one made before the change stays as it was. A single-precision vector holds a number to about 7 digits at the moment it is
written, and an update in place rounds again each time, so a total built up by many updates can drift: use single only for data
read and analyzed, not for a running balance. A value read back from a single-precision vector (by `vector-ref`, `table-row`, ...)
comes back as the short decimal the `float32` holds, `0.964`, not the `0.9639999866485596` it widens to. The examples in
this manual show numbers to about 7 digits; the interpreter prints a double in full (`0.9611687812379853`).

#### `(vector a b ...)`, `#(a b ...)`
Builds a vector from its arguments. `#(...)` is reader syntax for a vector
*literal* (its contents are NOT evaluated, unlike `(vector ...)`'s
arguments, which are).

```lisp
(vector 1 2 3)                 ; => #(1 2 3)
#(1 2 3)                       ; => #(1 2 3)
```

#### `(make-vector n [fill])`
A new vector of `n` copies of `fill` (default `0`).

```lisp
(make-vector 3)                ; => #(0 0 0)
(make-vector 3 9)               ; => #(9 9 9)
```

#### `(vector-ref v i)`
Element at index `i` (no bounds check — see caveat above).

```lisp
(vector-ref #(10 20 30) 1)     ; => 20
```

#### `(vector-set! v i x)`
Mutates element `i` to `x` in place. Returns `'()`.

```lisp
(define v (vector 1 2 3))
(vector-set! v 1 99)
v                               ; => #(1 99 3)
```

#### `(vector-update! v i op arg...)`, `(vector-increment! v i [n])`
Standard macros that change one element of a vector by an operation on it. `vector-update!` replaces element `i` of `v` with
`(op element arg...)` and returns the new value; `op` is written where a function's name would be: `+`, `max`, or a
`(lambda ...)`. `v` and `i` are evaluated once each, so `(vector-update! (f) (g) + 1)` calls `f` and `g` once. `vector-increment!` is
the commonest case: it adds `n` (1 unless given) to the element, as `incf` does to a variable. Both return the new value.

```lisp
(define v (vector 10 20 30))
(vector-update! v 1 + 5)                          ; => 25
(vector-update! v 0 max 99)                       ; => 99
(vector-update! v 2 (lambda (x) (* x x)))         ; => 900
v                                                 ; => #(99 25 900)
(define counts (make-vector 3 0))
(vector-increment! counts 2)                      ; => 1
(vector-increment! counts 2 4)                    ; => 5
counts                                            ; => #(0 0 5)
```

#### `(vector-length v)`
Number of elements.

```lisp
(vector-length #(1 2 3))       ; => 3
```

#### `(vector-fill! v x)`
Mutates every element of `v` to `x` in place. Returns `'()`.

```lisp
(define v (vector 1 2 3))
(vector-fill! v 0)
v                               ; => #(0 0 0)
```

#### `(vector-copy v)`
A new, independent shallow copy.

```lisp
(vector-copy #(1 2 3))         ; => #(1 2 3), a distinct vector
```

#### `(vector-map f v)`
Applies `f` to each element of `v` (one vector only — no index argument),
returning a new vector of the results. See `vectors-map`, below, for the
multi-vector version.

```lisp
(vector-map (lambda (x) (* x x)) #(1 2 3))   ; => #(1 4 9)
```

#### `(vector-append v1 v2 ...)`
Concatenates any number of vectors into a new one.

```lisp
(vector-append #(1 2) #(3 4))  ; => #(1 2 3 4)
```

#### `(vector->list v)`, `(list->vector l)`
Convert between a vector and a proper list.

```lisp
(vector->list #(1 2 3))        ; => (1 2 3)
(list->vector (list 1 2 3))    ; => #(1 2 3)
```

#### `(vector-iterate first count f)`
Builds a `count`-element vector: the first element is `first`, and each
following element is `(f previous-element)`. Works for numbers or dates
(e.g. with `date-add-days` as `f`, to build a vector of consecutive dates).
Raises `LispError` if `count` is negative.

```lisp
(vector-iterate 1 5 (lambda (x) (* x 2)))    ; => #(1 2 4 8 16)
```

#### `(vector-slice v start [end])`
Sub-vector from `start` up to (not including) `end`, which defaults to the
end of the vector.

```lisp
(vector-slice #(1 2 3 4 5) 1 3)   ; => #(2 3)
```

#### `(vector-take v n)`
The first `n` elements, as a new vector.

```lisp
(vector-take #(1 2 3 4 5) 2)   ; => #(1 2)
```

#### `(vector-drop v n)`
All but the first `n` elements, as a new vector.

```lisp
(vector-drop #(1 2 3 4 5) 2)   ; => #(3 4 5)
```

#### `(vectors-shuffle (list v1 v2 ...) [seed])`
Returns a Lisp list of new vectors, all permuted with the *same* random
ordering — for shuffling a set of aligned x/y-style vectors together
without losing their row-by-row correspondence, e.g. before splitting into
a training subset and a held-out subset. All input vectors must be the
same length (`LispError` otherwise). `seed` (optional) makes the shuffle
reproducible; omitted, uses an unseeded random generator.

```lisp
(define shuffled (vectors-shuffle (list prices demand) 42))
(define prices2 (car shuffled))
(define demand2 (car (cdr shuffled)))
```

#### `(vectors-map f (list v1 v2 ...) [default])`
The multi-vector generalization of `vector-map`. Element `J` of the result
is `f` applied to `(vector-ref v1 J)`, `(vector-ref v2 J)`, ..., **followed
by the integer `J` itself as one extra, final argument** — so `f` needs
one parameter per input vector plus one more for the index. If the input
vectors aren't all the same length: with no `default` argument, stops at
the length of the *shortest* one (elements past that are never visited);
with a `default` argument, the result runs out to the length of the
*longest* one, and any vector that's run out of real elements contributes
`default` in its place for the remaining positions.

```lisp
(vectors-map (lambda (a b i) (list a b i))
             (list (vector 10 20) (vector 1 2 3)))
; => #((10 1 0) (20 2 1))           -- stops at the shorter vector (length 2)

; + would happily sum the index in too (it takes any number of numeric
; args) -- e.g. (+ 2 20 1) is 23, not 22 -- so when you don't actually
; want the index, use a small lambda that just ignores its last argument:
(vectors-map (lambda (a b i) (+ a b)) (list (vector 1 2 3) (vector 10 20)) 0)
; => #(11 22 3)
```

### Vector math and statistics

(In `lisp_vector_math.py`.) These work on a whole vector at once, as one
numpy operation, so they're fast even on millions of values — far faster
than a Lisp loop over `vector-ref`. Use them in place of `vector-map` with
a lambda whenever there's one that does the job.

**Vectors and numbers.** Arithmetic and comparisons take two vectors of
the **same length** (a different length is an error), or a vector and a
single number, which is used with every element. A date counts as its day
number, so subtracting two vectors of dates gives the days between them.

**The ordinary operators work on vectors too.** `(* balance 0.01)` is the
same as `(vector-mul balance 0.01)`, and `(> balance 1500)` the same as
`(vector> balance 1500)` — see "Arithmetic on vectors", under
"Arithmetic". The `vector-` names below do the same thing, for two
arguments.

**Missing values** are NaN, "not a number", which you write as `nan`:
a SQLite NULL in a numeric column, a blank in a CSV column of numbers, a
division by zero, or a lag that reaches before the start of a series.
Arithmetic involving NaN gives NaN, and **every statistic below skips NaN
values** (so `vector-mean` is the average of the values that are present).
In a vector of strings or dates, `'()` plays the same role.

**Results** are stored like any other vector (see "Vectors", above): whole
numbers stay integers, anything with a fraction is a decimal (a `float64`, unless single precision is asked for), and a
comparison gives a vector of `0` and `1`.

#### Arithmetic

#### `(vector-add a b)`, `(vector-sub a b)`, `(vector-mul a b)`, `(vector-div a b)`, `(vector-pow a b)`
`a + b`, `a - b`, `a * b`, `a / b`, and `a` to the power `b`, element by
element. Either argument (but not both) may be a single number. Dividing by
zero gives `inf` or `nan` rather than an error.

```lisp
(vector-add #(1 2 3) #(10 20 30))    ; => #(11 22 33)
(vector-sub #(10 20 30) 1)           ; => #(9 19 29)
(vector-mul #(1 2 3) 2.5)            ; => #(2.5 5.0 7.5)
(vector-div #(1 2 3) #(2 0 4))       ; => #(0.5 inf 0.75)
(vector-pow #(1 2 3) 2)              ; => #(1.0 4.0 9.0)
(vector-add #(1 2 3) #(10 20))       ; an error: the vectors have different lengths
```

#### `(vector-log v)`, `(vector-exp v)`, `(vector-sqrt v)`, `(vector-abs v)`
The natural log, e to the power, square root, and absolute value of each
element. The log or square root of a negative number is `nan`.

```lisp
(vector-sqrt #(1 4 9))               ; => #(1.0 2.0 3.0)
(vector-abs #(-2 3))                 ; => #(2 3)
```

#### `(vector-round v [decimals])`
Each element rounded to `decimals` places (default 0). An exact half rounds
to the even neighbor, like `round`.

```lisp
(vector-round #(1.26 2.5 3.5) 1)     ; => #(1.3 2.5 3.5)
(vector-round #(2.5 3.5))            ; => #(2.0 4.0)
```

#### `(vector-rank v)`
Where each element stands among the others: 1 for the smallest, up to the number of
elements for the largest. Equal elements share the average of the ranks they cover, and
a missing value (`nan`) stays missing. Ranks are what to use when a few extreme values
would decide an average or a spread.

```lisp
(vector-rank #(30 10 20))           ; => #(3.0 1.0 2.0)
(vector-rank #(5 7 5 9))            ; => #(1.5 3.0 1.5 4.0)
```

#### `(vector-clip v low high)`
Each element limited to the range `low` to `high`; pass `'()` for no limit
on one side. Useful for capping outliers, e.g. an LTV over 150.

```lisp
(vector-clip #(5 50 150) 10 100)     ; => #(10 50 100)
(vector-clip #(5 50 150) '() 100)    ; => #(5 50 100)
```

#### `(matrix-vector-product weights x)`
The product of a matrix and a vector. The matrix is one flat vector of its rows, one
after another: with `n` the length of `x`, it has `(length weights) / n` rows, and the
result has a number for each row, that row's dot product with `x`. A neural network's
layer is this, with a row of weights for each unit. The rows must divide evenly.

```lisp
(matrix-vector-product #(1 2 3 4 5 6) #(1 0 1))     ; => #(4.0 10.0)   two rows of three
```

#### `(vector-outer a b)`
The outer product of `a` and `b` as one flat vector: element `i * (length b) + j` is
`a[i] * b[j]`, so there is a row for each element of `a`, that row being `b` scaled by
it. A layer's change to its weights is the outer product of its units' errors and its
inputs.

```lisp
(vector-outer #(1 2) #(3 4 5))                       ; => #(3.0 4.0 5.0 6.0 8.0 10.0)
```

#### `(transpose-matrix-vector-product weights d)`
The product of the transpose of a matrix and a vector, with the matrix kept as
`matrix-vector-product` keeps it: one flat vector of its rows, one row for each element
of `d`. The result has, for each column, the sum over the rows of the row's element
times the element of `d`. Passing an error back through a layer is this.

```lisp
(transpose-matrix-vector-product #(1 2 3 4 5 6) #(1 10))   ; => #(41.0 52.0 63.0)
```

#### Comparisons, masks, and picking elements

A comparison gives a **mask**: a vector of `1` (true) and `0` (false), one
per element. Masks combine with `vector-and`, `vector-or`, and
`vector-not`; `vector-select` keeps the elements where a mask is true, and
`table-filter` keeps the rows of a table where it's true.

#### `(vector= a b)`, `(vector/= a b)`, `(vector< a b)`, `(vector<= a b)`, `(vector> a b)`, `(vector>= a b)`
Compare element by element: equal, not equal, less than, and so on. Either
argument may be a single value. All six also work on strings (in
alphabetical order) and dates; ordering a number against a string is an
error. A missing value (`nan`, or `'()` in strings and dates) is never equal
to anything, itself included, and is neither less nor greater than anything,
so only `vector/=` is true of it.

```lisp
(vector> #(1 5 10) 4)                        ; => #(0 1 1)
(vector= (vector "CA" "NY" "CA") "CA")       ; => #(1 0 1)
(vector< (vector "CA" "NY" nan) "M")         ; => #(1 0 0)
(vector/= (vector "CA" "NY" nan) "CA")       ; => #(0 1 1)
(vector<= (vector (date 2020 1 1) (date 2021 1 1)) (date 2020 6 1))   ; => #(1 0)
```

#### `(vector-and m1 m2 ...)`, `(vector-or m1 m2 ...)`, `(vector-not m)`
Combine masks: `1` where every mask is true, where any is true, or where
the mask is false. Any nonzero number counts as true; `0` and `nan` count
as false.

```lisp
(define rates #(3.5 6.0 7.2))
(vector-and (vector> rates 4) (vector< rates 7))   ; => #(0 1 0)
(vector-or #(1 0 0) #(0 0 1))                      ; => #(1 0 1)
(vector-not #(1 0 1))                              ; => #(0 1 0)
```

#### `(vector-where mask a b)`
Element by element, `a` where the mask is true and `b` where it's false.
`a` and `b` are vectors or single values (numbers, strings, or dates).

```lisp
(vector-where (vector> #(1 5 10) 4) "big" "small")        ; => #("small" "big" "big")
(vector-where (vector> #(1 5 10) 4) #(100 200 300) 0)     ; => #(0 200 300)
```

#### `(vector-select v mask)`
Just the elements of `v` where the mask is true, in order.

```lisp
(vector-select #(10 20 30 40) #(1 0 1 0))   ; => #(10 30)
```

#### `(vector-gather v positions)`, `(vector-positions v items)`, `(vector-grid rows columns)`
Three ways to work with the *positions* of elements (counting from 0), for code
that builds a table of combinations without a loop.

`vector-gather` is the elements of `v` at those positions, in that order (a
position can come up more than once; strings and dates work too).
`vector-positions` goes the other way: for each element of `items`, where in
`v` it is (the first place, if it's there more than once), or `-1` if it
isn't. `vector-grid` gives every pair of a row number from 0 to `rows` - 1 and
a column number from 0 to `columns` - 1, as a list of two vectors (the row
numbers change slowest); with a mask, it gives the pairs `i < j`, say.

```lisp
(define strikes #(95 100 105 110))
(vector-gather strikes #(3 0 0 2))                       ; => #(110 95 95 105)
(vector-positions strikes #(105 107 95))                 ; => #(2 -1 0)
(vector-grid 2 3)                                        ; => (#(0 0 0 1 1 1) #(0 1 2 0 1 2))

; the strikes that have another strike 10 above them: where they are, and where the other is
(define up (vector-positions strikes (+ strikes 10)))
up                                                       ; => #(2 3 -1 -1)
(vector-select (vector-range 4) (>= up 0))               ; => #(0 1)
(vector-gather strikes (vector-select up (>= up 0)))     ; => #(105 110)
```

A position that is `-1` (not found) is an error for `vector-gather`: take those
out first, as the last two lines do.

#### `(vector-nan? v)`, `(vector-fill-nan v value)`, `(vector-fill-forward v)`
`vector-nan?` gives a mask of the missing elements. `vector-fill-nan`
replaces each missing element with `value`. `vector-fill-forward` replaces
each with the nearest earlier value that isn't missing (missing values
before the first real one stay missing) — e.g. to carry a monthly value
through months with no new data.

```lisp
(vector-nan? (vector 1.5 nan 3))                   ; => #(0 1 0)
(vector-fill-nan (vector 1.5 nan 3) 0)             ; => #(1.5 0.0 3.0)
(vector-fill-forward (vector nan 1.5 nan nan 3))   ; => #(nan 1.5 1.5 1.5 3.0)
```

#### Statistics

Each of these skips missing values; with no values present, the result is
`nan`.

#### `(vector-sum v)`, `(vector-count v)`
The total of the values, and how many values aren't missing.

```lisp
(vector-sum #(1 2 3 4))              ; => 10
(vector-sum (vector 1.5 nan 2))      ; => 3.5
(vector-count (vector 1.5 nan 2))    ; => 2
```

#### `(vector-mean v)`, `(vector-median v)`
The average, and the middle value (the average of the two middle values
when there's an even number).

```lisp
(vector-mean (vector 1 2 3 nan))     ; => 2.0
(vector-median #(5 1 3 2))           ; => 2.5
```

#### `(vector-variance v [population?])`, `(vector-stdev v [population?])`
The variance and standard deviation. By default these are the *sample*
statistics (dividing by n − 1); pass `#t` for the population versions
(dividing by n).

```lisp
(vector-variance #(2 4 4 4 5 5 7 9))       ; => 4.571428571428571
(vector-stdev #(2 4 4 4 5 5 7 9) #t)       ; => 2.0
```

#### `(vector-min v)`, `(vector-max v)`
The smallest and largest value. These also work on vectors of dates or of
strings (alphabetical order).

```lisp
(vector-min #(3 1 2))                                    ; => 1
(vector-max (vector (date 2020 1 1) (date 2021 6 1)))    ; => 2021-06-01
(vector-min (vector "pear" "apple"))                     ; => "apple"
```

#### `(vector-quantile v q)`
The value below which a fraction `q` of the values fall (`q` between 0 and
1; 0.5 is the median), interpolating between values. `q` may be a vector of
fractions, giving a vector of results.

```lisp
(vector-quantile #(1 2 3 4 5) 0.25)            ; => 2.0
(vector-quantile #(1 2 3 4 5) #(0.1 0.5 0.9))  ; => #(1.4 3.0 4.6)
```

#### `(vector-weighted-mean v weights)`
`sum(v × w) / sum(w)` — e.g. a balance-weighted average coupon (WAC).
Positions where either value is missing are skipped.

```lisp
(vector-weighted-mean #(5 7) #(100 300))   ; => 6.5
```

#### `(vector-correlation a b)`, `(vector-covariance a b [population?])`
The (Pearson) correlation, between −1 and 1, and the sample covariance
(population with `#t`). Positions where either value is missing are
skipped.

```lisp
(vector-correlation #(1 2 3 4) #(2 4 6 8))   ; => 1.0
(vector-covariance #(1 2 3 4) #(2 4 6 8))    ; => 3.3333333333333335
```

#### Time series

These treat a vector as values in time order, one per period (e.g. one per
month). **Loan-level data** — many loans, each with its own run of months
— needs the optional `groups` argument (e.g. the loan-id column): then a
lag never reaches from one loan's rows into another's. For that, the rows
must be sorted by loan and then by month, with one row per month (see
`table-sort`).

#### `(vector-lag v [n default groups])`
Each element's value `n` periods earlier (`n` defaults to 1; a negative
`n` looks ahead instead). **Where that reaches before the start of the
vector — or into another group — the result is `default`**, which is
`nan` if you don't give one (`'()` for a vector of strings or dates).

```lisp
(vector-lag #(10 20 30 40))                   ; => #(nan 10.0 20.0 30.0)
(vector-lag #(10 20 30 40) 2 0)               ; => #(0 0 10 20)
(vector-lag #(10 20 30 40) -1)                ; => #(20.0 30.0 40.0 nan)
(vector-lag #(10 20 30 40 50) 1 0 (vector "a" "a" "a" "b" "b"))   ; => #(0 10 20 0 40)
```

The last example lags each loan's balance separately: loan `"b"`'s first
month gets the default `0`, not loan `"a"`'s last value. That's how to get
each loan's **beginning-of-month balance** from its end-of-month balance.

#### `(vector-diff v [n groups])`, `(vector-pct-change v [n groups])`
The change from `n` periods earlier (default 1), and the fractional change
(`0.1` means up 10%). `nan` where there's no earlier value.

```lisp
(vector-diff #(100 103 101 110))       ; => #(nan 3.0 -2.0 9.0)
(vector-pct-change #(100 110 99))      ; => #(nan 0.1 -0.1)
```

#### `(vector-cumsum v)`, `(vector-cumprod v)`
Running totals and running products. `vector-cumprod` turns monthly
survival rates (1 − SMM) into the fraction of a pool still outstanding, or
monthly discount factors into cumulative ones. A missing value counts as 0
(for a sum) or 1 (for a product) but stays missing in the result.

```lisp
(vector-cumsum #(1 2 3 4))             ; => #(1 3 6 10)
(vector-cumprod #(0.5 0.5 0.5))        ; => #(0.5 0.25 0.125)
```

#### `(vector-rolling-mean v window)`, `(vector-rolling-sum v window)`
The average (or total) of each `window` consecutive values, ending at each
element; `nan` for the first `window − 1` elements. A window containing a
missing value is `nan`.

```lisp
(vector-rolling-mean #(1 2 3 4 5) 3)   ; => #(nan nan 2.0 3.0 4.0)
```

#### `(vector-drawdowns dates values percent)`
Each time `values` fell more than `percent` percent (e.g. `10` or `20`)
below their previous high — a market's or a portfolio's drawdowns.
`dates` and `values` are vectors of the same length, oldest first; the
values must be above 0, and missing ones are skipped. The result is a
table (in `lisp_tables.py`) with a row per drop:

| Column | What it is |
|---|---|
| `peak-date`, `peak` | the high the values fell from |
| `below-date` | the first date they were more than `percent` below it |
| `trough-date`, `trough` | the lowest point before they got back to the high |
| `drop-pct` | how far the trough is below the high, in percent |
| `recovery-date` | the first date they were back at the high or above; `'()` if they haven't been yet |

A drop is counted once: it lasts until the values get back to the high,
and only after that can the next one begin, from a new high.

```lisp
(define d (vector (date 2020 1 1) (date 2020 1 2) (date 2020 1 3) (date 2020 1 4)
                  (date 2020 1 5) (date 2020 1 6) (date 2020 1 7) (date 2020 1 8)))
(display-table (vector-drawdowns d #(100 95 85 88 80 101 120 100) 10))
; peak-date    peak  below-date  trough-date  trough   drop-pct  recovery-date
; ----------  -----  ----------  -----------  ------  ---------  -------------
; 2020-01-01  100.0  2020-01-03  2020-01-05     80.0       20.0  2020-01-06
; 2020-01-07  120.0  2020-01-08  2020-01-08    100.0  16.666666
```

With prices from FRED, say the S&P 500's 20% drops:

```lisp
(define sp (fred-table creds "SP500"))
(display-table (vector-drawdowns (table-column sp "date") (table-column sp "SP500") 20))
```

#### Building vectors

#### `(vector-range end)`, `(vector-range start end [step])`
The numbers from `start` (default 0) up to, but not including, `end`.

```lisp
(vector-range 5)            ; => #(0 1 2 3 4)
(vector-range 2 10 3)       ; => #(2 5 8)
```

#### `(vector-unique v)`
The distinct values of `v`, sorted.

```lisp
(vector-unique (vector 3 1 3 2 1))     ; => #(1 2 3)
(vector-unique (vector "b" "a" "b"))   ; => #("a" "b")
```

#### `(interpolate x xs ys [:smooth #t])`
The value at `x` of the line through the points `(xs[i], ys[i])`: straight between
them, and flat beyond the first and the last. `x` is a number, or a vector of them,
and so is the answer. `xs` must rise, and be as long as `ys`. With `:smooth #t` the
curve through them is smooth instead (a monotone cubic, as PCHIP makes: it goes up
and down only where the points do, so it never overshoots them, and the line it
makes has no corners). A yield curve between the
maturities that are quoted, for one -- yields of 0.5, 1, and 2 percent at 5, 10, and 30 years:

```lisp
(interpolate 7.5 (vector 5 10 30) (vector 0.5 1 2))                 ; => 0.75
(interpolate (vector 1 5 20 40) (vector 5 10 30) (vector 0.5 1 2))   ; => #(0.5 0.5 1.5 2.0)
(interpolate (vector 1 5 7.5 10 20 40) (vector 5 10 30) (vector 0.5 1 2) :smooth #t)
; => #(0.5 0.5 0.77410716 1.0 1.6535715 2.0)
(interpolate (vector 6 8 10 12 14) (vector 5 10 15) (vector 0 1 0) :smooth #t)      ; => #(0.36 0.84 1.0 0.84 0.36)
```

The last one goes up to the middle point and no higher: a spline that is smooth, but not
monotone, would rise above it between the points.

### Matrices

(In `lisp_matrix.py`.) A matrix is a **list of its rows**, each a vector (or a
list) of numbers, all of the same length. There is no special type for one, so
`(list-ref m i)` is row `i`, and `(vector-ref (list-ref m i) j)` is the number in
row `i` and column `j`, counting from 0. The results are lists of vectors.

#### `(matrix-solve a b)`
The `x` for which `a` times `x` is `b`: the solution of simultaneous equations.
Each equation is a row of `a` and a number of the vector `b`. For example, the
holdings of two bonds that together have a value of 1,000 and a duration of 5
years (value times duration is 5,000), when their durations are 2 and 10:

```lisp
(define equations '((1  1)          ; the values add up to 1,000
                    (2 10)))        ; the values times the durations add up to 5,000
(matrix-solve equations (vector 1000 5000))      ; => #(625.0 375.0)
```

`b` can be a matrix as well, each of its columns a problem of its own. If the
equations don't have exactly one solution, it is an error that says so:

```lisp
(matrix-solve '((1 1) (2 2)) (vector 1 2))
; an error: matrix-solve: the matrix is singular, so there is no single answer
```

#### `(matrix-multiply a b)`
The product of two matrices: the number in row `i` and column `j` is row `i` of
`a` times column `j` of `b`, added up. Either one can be a vector, and then so is
the result: `b`, for a column, or `a`, for a row. For example, the chances of a
borrower who is current or late now being current or late next month, and in
two months:

```lisp
(define next-month '((0.98 0.02)        ; from current: to current, to late
                     (0.50 0.50)))      ; from late
(matrix-multiply (vector 100 0) next-month)             ; => #(98.0 2.0)     of 100 loans that are current
(matrix-multiply (vector 100 0) (matrix-multiply next-month next-month))   ; => #(97.04 2.96)
```

#### `(matrix-transpose a)`, `(matrix-inverse a)`, `(identity-matrix n)`
`matrix-transpose` makes the rows into columns. `matrix-inverse` gives the matrix
that, multiplied by `a`, is the identity matrix, which `identity-matrix` makes: `1`
on the diagonal, and `0` elsewhere. `a` must be square, and an `a` that has no inverse
is an error, as for `matrix-solve`. To solve equations, `matrix-solve` is quicker and
more exact than multiplying by the inverse.

```lisp
(matrix-transpose '((1 2 3) (4 5 6)))        ; => (#(1.0 4.0) #(2.0 5.0) #(3.0 6.0))
(matrix-inverse '((2 0) (0 4)))              ; => (#(0.5 0.0) #(0.0 0.25))
(identity-matrix 2)                          ; => (#(1.0 0.0) #(0.0 1.0))
```

### Tables

(In `lisp_tables.py`.) A **table** is a list of `(name . vector)` columns,
all the same length — exactly what `sqlite-query`, `load-csv`,
`http-get-csv`, `series-table`, and `tastytrade-option-chain` return, and
what `display-table` and `write-columns-csv` accept. There's no separate table type, so a table is
ordinary Lisp data: `(car t)` is its first column, and `(cdr (car t))`
that column's vector.

The functions below select, filter, sort, group, join, and summarize
tables. Each returns a **new** table and leaves its argument unchanged.
They work on whole columns with numpy, so tables of millions of rows are
practical. Column names are strings; where a function takes several, pass
a list — `(list "state" "month")` — or just one name by itself.

To look at a table, use `(display-table t)` — a rendered table in Jupyter
and a text table at the console (a cell whose value is a table shows it so too) — with
a format for each column's numbers, if you like (see "Displaying
tables"). To work with it a row at a time, see "Rows", below.

Most examples in this section use this small table of loans:

```lisp
(define loans (make-table "id"      (vector "a" "a" "b" "b" "c")
                          "month"   #(1 2 1 2 1)
                          "state"   (vector "CA" "CA" "NY" "NY" "CA")
                          "balance" #(100 90 200 195 50)
                          "rate"    #(6.0 6.0 4.5 4.5 7.25)))
```

#### `(make-table name1 vector1 name2 vector2 ...)`
A table from alternating column names and vectors, which must all be the
same length.

```lisp
(make-table "x" #(1 2) "y" #(3 4))     ; => (("x" . #(1 2)) ("y" . #(3 4)))
```

#### `(table? x)`
`#t` if `x` is a table: a list of `(name . vector)` columns, all the same
length.

```lisp
(table? (make-table "x" #(1 2)))       ; => #t
(table? (list 1 2))                    ; => #f
```

#### `(table-column-names t)`, `(table-column t name)`, `(table-row-count t)`
The column names, the vector of one column (an error, listing the
columns, if there's none by that name), and the number of rows.

```lisp
(define t (make-table "id" (vector "a" "b") "balance" #(100 90)))
(table-column-names t)            ; => ("id" "balance")
(table-column t "balance")        ; => #(100 90)
(table-row-count t)               ; => 2
```

#### `(with-columns (column...) table body...)`
Evaluates `table` once, binds a variable to each column listed, and
evaluates the `body` forms, returning the last one's value. It saves
writing `(table-column t "...")` for each column a calculation uses, as
Common Lisp's `with-slots` does for an object's slots. Each column is
written as either:

- `name`: a variable called `name`, for the column of the same name. A
  name keeps its case, so `SP500` is the column `"SP500"`.
- `(variable "column")`: a variable called `variable`, for the column
  `"column"`. Use it when the column's name would hide a function the
  body calls, or can't be a variable at all, such as `"2024"` or a name
  with spaces.

**Watch out for `date`.** Variables and functions share one namespace, so
a variable named `date` hides the `date` function inside the body:
`(date 2024 1 3)` there fails with "not a procedure". Nearly every dated
table has a `date` column, so give it another name, as in
`((day "date") close)` below. Other column names that are also functions
include `last` (in `schwab-quotes`), and `count`, `min`, and `max` (in
`table-describe`).

```lisp
(define loans (make-table "balance" #(100 90 200 195 50)
                          "rate"    #(6.0 6.0 4.5 4.5 7.25)))
(with-columns (balance rate) loans
  (vector-weighted-mean rate balance))               ; => 5.165354330708661

(define prices (make-table "date"  (vector (date 2024 1 2) (date 2024 1 3) (date 2024 1 4))
                           "close" #(100 104 102)))
(with-columns ((day "date") close) prices
  (vector-select close (>= day (date 2024 1 3))))    ; => #(104 102)
```

It's a standard macro (in `macros_init.lsp`). The last example becomes
this `let`, as `macroexpand-1` shows:

```
(let ((%with-columns-table-1 prices))
  (let ((day (table-column %with-columns-table-1 "date"))
        (close (table-column %with-columns-table-1 "close")))
    (vector-select close (>= day (date 2024 1 3)))))
```

- The variables exist only in the body, as with `let`.
- They're the table's own vectors, as `table-column` gives them, not
  copies: `vector-set!` on one changes the table. `set!` changes only the
  variable.
- A column that isn't in the table is an error that lists the table's
  columns.
- To work one row at a time, `with-struct` makes each of a row's values a
  variable (see "Rows", below).

**Rows.** A table is stored as columns, which suits formulas that work on
whole columns: `(* (table-column t "balance") 0.01)`. Some data is better
seen one row at a time — each option in an option chain is a thing of its
own. `table-rows` gives the rows of a table, each as a **row**: a struct
(see "Structs") whose slots are the table's columns. `row-ref` reads one
value from a row, `with-struct` makes each column a variable, `filter`
keeps the rows you want, and `display-table` shows a list of rows as a
table. `table-from-rows` makes a table from rows again. So you can use
whichever view suits the question:

```lisp
(define options
  (make-table "symbol" (vector "SPY C660" "SPY C670" "SPY P650" "SPY P640")
              "type"   (vector "Call" "Call" "Put" "Put")
              "strike" #(660 670 650 640)
              "iv"     #(0.18 0.17 0.23 0.26)
              "price"  #(12.40 7.25 6.80 0.95)))

; Whole columns at once: the options with implied volatility over 20%.
(table-column (table-filter options (> (table-column options "iv") 0.2)) "symbol")
                                   ; => #("SPY P650" "SPY P640")

; One row at a time: the same question, asked of each option.
(define (volatile? option)
  (with-struct option (> iv 0.2)))
(map (lambda (option) (row-ref option "symbol"))
     (filter volatile? (table-rows options)))     ; => ("SPY P650" "SPY P640")

(display-table (filter volatile? (table-rows options))
               '(("strike" ",.2f") ("iv" ".1%") ("price" ",.2f")))
```

The last line prints

```
symbol    type  strike     iv  price
--------  ----  ------  -----  -----
SPY P650  Put   650.00  23.0%   6.80
SPY P640  Put   640.00  26.0%   0.95
```

A row has one variable for each column, so in `with-struct` a column name
hides a procedure of the same name for the length of its body (a column
called `list` would hide `list`). `row-ref` works with any column name,
including one with a space in it.

#### `(table-rows t)`
The table's rows, in order, as a list of rows (see "Rows", above). A row
prints as `#S(row :name value ...)`.

```lisp
(define t (make-table "id" (vector "a" "b") "balance" #(100 90)))
(table-rows t)                    ; => (#S(row :id "a" :balance 100) #S(row :id "b" :balance 90))
```

#### `(table-row t i)`
Row `i` (counting from 0), as a row.

```lisp
(define t (make-table "id" (vector "a" "b") "balance" #(100 90)))
(table-row t 1)                   ; => #S(row :id "b" :balance 90)
(with-struct (table-row t 1) (list id balance))   ; => ("b" 90)
```

#### `(row-ref row name)`
The value in the row's column called `name`, a string or a symbol. An
error if the row has no such column (the message lists the columns it
has).

```lisp
(define t (make-table "id" (vector "a" "b") "balance" #(100 90)))
(row-ref (table-row t 0) "balance")   ; => 100
```

#### `(table-from-rows rows [names])`
A table made from a list of rows. Each row is a row from `table-rows` or
`table-row` (or any struct), whose slots become the columns; given
`names`, just those columns, in that order. Or each row is a hash table —
such as a JSON object becomes, from `http-get-json` or `tastytrade-get` —
whose keys become the columns, in the order they first appear (a row
without a key is missing it); a key whose values include a hash table or
a list is left out, since a table can't hold those, and `#t`/`#f` become
1 and 0. Or each row is a list of values, one per column, and `names`
gives the columns' names. Each column is read the way `load-csv` reads
one: a column of numbers holds NaN where a row has `'()`, and a column of
`YYYY-MM-DD` strings becomes dates.

```lisp
(define t (make-table "id" (vector "a" "b") "balance" #(100 90)))
(table-from-rows (reverse (table-rows t)))    ; => (("id" . #("b" "a")) ("balance" . #(90 100)))
(table-from-rows (list (list "x" 1) (list "y" '())) (list "name" "n"))
                                              ; => (("name" . #("x" "y")) ("n" . #(1.0 nan)))
```

#### `(table-head t [n])`, `(table-tail t [n])`, `(table-slice t start [end])`
The first `n` rows (default 10); the last `n` rows (default 10), such as
the latest months of a time series; and the rows from `start` up to, but
not including, `end` (default: to the end).

```lisp
(define t (make-table "x" #(10 20 30 40)))
(table-head t 2)                  ; => (("x" . #(10 20)))
(table-tail t 2)                  ; => (("x" . #(30 40)))
(table-slice t 1 3)               ; => (("x" . #(20 30)))
```

#### `(table-select t names)`, `(table-drop-columns t names)`
Just the named columns, in the order given; or every column except those.

```lisp
(define t (make-table "id" (vector "a" "b") "balance" #(100 90) "rate" #(6.0 4.5)))
(table-select t (list "rate" "id"))   ; => (("rate" . #(6.0 4.5)) ("id" . #("a" "b")))
(table-drop-columns t "rate")         ; => (("id" . #("a" "b")) ("balance" . #(100 90)))
```

#### `(table-add-column t name values)`
The table with a column added at the end — or replaced, if it already has
one by that name. `values` is a vector with one value per row, or a single
value to put in every row. Compute a new column with the vector math
functions:

```lisp
(define t (make-table "balance" #(100 200) "rate" #(6.0 4.5)))
(table-add-column t "interest" (vector-div (vector-mul (table-column t "balance")
                                                       (table-column t "rate"))
                                           1200))   ; => (("balance" . #(100 200)) ("rate" . #(6.0 4.5)) ("interest" . #(0.5 0.75)))
(table-add-column t "pool" "P1")   ; => (("balance" . #(100 200)) ("rate" . #(6.0 4.5)) ("pool" . #("P1" "P1")))
```

#### `(table-add-columns t columns)`
The table with several columns added, one after another as `table-add-column`
adds one. `columns` is a list of `(name . values)` pairs, each `values` a
vector or a single value:

```lisp
(define t (make-table "balance" #(100 200)))
(table-add-columns t (list (cons "rate" #(6.0 4.5)) (cons "pool" "P1")))
; => (("balance" . #(100 200)) ("rate" . #(6.0 4.5)) ("pool" . #("P1" "P1")))
```

#### `(table-rename-column t old new)`
The table with one column renamed.

```lisp
(table-rename-column (make-table "upb" #(100)) "upb" "balance")   ; => (("balance" . #(100)))
```

#### `(table-filter t mask)`
Just the rows where the mask is true. The mask is a vector of `1` and `0`,
one per row, as the vector comparisons make (see "Comparisons, masks, and
picking elements", above); combine conditions with `vector-and` and
`vector-or`.

```lisp
(define t (make-table "state" (vector "CA" "NY" "CA") "balance" #(100 200 50)))
(table-filter t (vector> (table-column t "balance") 75))   ; => (("state" . #("CA" "NY")) ("balance" . #(100 200)))
(table-filter t (vector-and (vector= (table-column t "state") "CA")
                            (vector< (table-column t "balance") 75)))   ; => (("state" . #("CA")) ("balance" . #(50)))
```

#### `(table-where t column value [:key f] [:test predicate])`
Just the rows whose `column` holds `value`, or, if `value` is a list, any
of its values. It's the same as `table-filter` with an `=` mask, for the
commonest filter. Values match as `equal?` matches them: text, numbers,
and dates. To match some other way — ignoring case, say — give `:key` or
`:test` (see "Matching with `:key` and `:test`", below). `:key` is applied
to `value` as well as to the cells.

```lisp
(define t (make-table "state" (vector "CA" "NY" "TX") "balance" #(100 200 50)))
(table-where t "state" "NY")                ; => (("state" . #("NY")) ("balance" . #(200)))
(table-where t "state" (list "CA" "TX"))    ; => (("state" . #("CA" "TX")) ("balance" . #(100 50)))
(table-where t "state" "ny" :key string-downcase)   ; => (("state" . #("NY")) ("balance" . #(200)))
```

#### `(table-sort t names [descending?])`
The rows sorted by one column, or by several (by the first name, then ties
by the next, and so on). Ascending, unless `descending?` is `#t`. Rows that
tie keep their original order. Missing values sort last (first when
descending).

```lisp
(define t (make-table "state" (vector "NY" "CA" "CA") "balance" #(200 100 50)))
(table-sort t "balance")                 ; => (("state" . #("CA" "CA" "NY")) ("balance" . #(50 100 200)))
(table-sort t (list "state" "balance"))  ; => (("state" . #("CA" "CA" "NY")) ("balance" . #(50 100 200)))
(table-sort t "balance" #t)              ; => (("state" . #("NY" "CA" "CA")) ("balance" . #(200 100 50)))
```

#### `(table-append t1 t2 ...)`
The rows of each table, one table after another — e.g. to combine monthly
files. The tables must have the same column names (matched by name, in
the first table's order). A table with no rows doesn't affect the kind of
values a column ends up with, so a table that starts empty can have rows
appended to it.

```lisp
(table-append (make-table "x" #(1 2)) (make-table "x" #(3)))   ; => (("x" . #(1 2 3)))
(table-append (make-table "x" (vector)) (make-table "x" #(3)))   ; => (("x" . #(3)))
```

#### `(table-group-by t keys aggregations [:key f] [:test predicate])`
One row per distinct value of the key column(s), sorted by key, holding
the key columns followed by one column per aggregation. Each aggregation
is a list:

| Aggregation | Result for each group |
|---|---|
| `(new-name 'count)` | the number of rows |
| `(new-name 'sum column)` | the total |
| `(new-name 'mean column)` | the average |
| `(new-name 'weighted-mean column weight-column)` | `sum(column × weight) / sum(weight)` — e.g. a balance-weighted coupon |
| `(new-name 'min column)`, `(new-name 'max column)` | the smallest and largest value (these work on strings and dates too) |
| `(new-name 'median column)`, `(new-name 'stdev column)` | the median, and the sample standard deviation |
| `(new-name 'weighted-median column weight-column)` | the middle value by weight: the smallest value at which the running total of weight, from the smallest value up, reaches half the group's weight |
| `(new-name '(percentile p) column)` | the `p`th percentile (`p` from 0 to 100), interpolated between values, as a spreadsheet's does — the 50th is the median |
| `(new-name '(weighted-percentile p) column weight-column)` | the smallest value at which the running total of weight reaches `p`% of the group's weight |
| `(new-name 'mode column)`, `(new-name 'weighted-mode column weight-column)` | the most common value, or the value with the most weight (a tie goes to the smallest value); works on strings and dates too |
| `(new-name 'representative column)` | the group's first value (in the table's order) that isn't missing — a value that stands for the group, for a column such as a state, which can't be added or averaged |
| `(new-name 'first column)`, `(new-name 'last column)` | the value in the group's first or last row, in the table's order |

Missing values are skipped. The function name can also be a string, e.g.
`"sum"`. `stratify` uses the same functions (see "Stratification
tables").

```lisp
(define loans (make-table "state"   (vector "CA" "CA" "NY" "NY" "CA")
                          "balance" #(100 90 200 195 50)
                          "rate"    #(6.0 6.0 4.5 4.5 7.25)))
(table-group-by loans "state"
                (list (list "loans" 'count)
                      (list "upb" 'sum "balance")
                      (list "wac" 'weighted-mean "rate" "balance")))   ; => (("state" . #("CA" "NY")) ("loans" . #(3 2)) ("upb" . #(240 395)) ("wac" . #(6.2604165 4.5)))
```

Group by several columns by passing a list of keys, e.g.
`(table-group-by loans (list "state" "month") ...)`.

To group values that differ only in case, say, give `:key` or `:test` (see
"Matching with `:key` and `:test`", below). With `:key`, the key columns
show what `f` made of each group's values — `"a"` for `"A"` and `"a"`, with
`string-downcase`. With `:test`, a group shows its first key value in sorted
order, and each value joins the first earlier group it matches.

```lisp
(define names (make-table "n" (vector "b" "A" "a") "v" #(1 2 3)))
(table-group-by names "n" (list (list "total" 'sum "v")) :key string-downcase)   ; => (("n" . #("a" "b")) ("total" . #(5 1)))
```

#### `(table-pivot t rows columns aggregation [:row-key f] [:column-key g] [:row-total spec] [:column-total spec] [:total-name text] [:empty value])`
A pivot table: a new table with a **row** for each distinct value of the column `rows`, a **column** for each distinct value of the column `columns`,
and in each cell what the `aggregation` gives of the rows of `t` that go with it. The rows and the columns are in order of their values. The
first column of the result has the name of `rows`; the others are named for the values of `columns`, written as they are (`"P"`, `"0.5"`, `"2026-10-22"`,
and `"missing"` for a value that is missing).

The **aggregation** is a summary function, `count`, or a list `(function column [weight-column])` as `table-group-by` has them, without the new
name: `(sum "balance")`, `(mean "wac")`, `(weighted-mean "wac" "balance")`, `((percentile 90) "balance")`. A cell that no row goes with is 0 for `count` and
`sum`, and missing (`nan`) for the others; `:empty` says what it is instead, a number or `'()`.

`:row-key f` and `:column-key g` apply a function to each value of the `rows` or the `columns` column, and rows whose results are equal go together, as `:key` does for
`table-group-by`: the rows are then a function of the column, such as a bucket of it. `(round-to-nearest x step)` rounds a number, or a vector, to the nearest multiple of
`step`, for buckets (0.5 for the nearest half, 50000 for the nearest fifty thousand).

`:row-total spec` adds a column with a summary of each row, and `:column-total spec` a last row with a summary of each column, named `"total"` (`:total-name` says
another name). The spec is `#t` for the aggregation of the cells again, or another one, such as `'(sum "balance")`: a total is of the *rows of the table*, not of the
cells, so that the total of a mean is the mean of the rows, not of the means of the cells. A column total puts the name in the first column, so that if that is a column of numbers it
is then a column of numbers and a word.

```lisp
(define loans (make-table "state" (vector "CA" "NY" "CA" "NY" "TX")
                          "occupancy" (vector "P" "P" "I" "P" "S")
                          "wac" #(6.1 6.4 6.6 6.9 7.2)
                          "balance" #(100 200 300 400 500)))
; the balance, by wac to the nearest half a percent and occupancy, with the total of each row
(define by-wac (table-pivot loans "wac" "occupancy" '(sum "balance")
                            :row-key (lambda (w) (round-to-nearest w 0.5)) :row-total #t))
(table-column-names by-wac)                                   ; => ("wac" "I" "P" "S" "total")
(table-column by-wac "wac")                                   ; => #(6.0 6.5 7.0)
(table-column by-wac "P")                                     ; => #(100 200 400)
(table-column by-wac "total")                                 ; => #(100 500 900)

; how many loans of each state have a balance in each bucket of 300, with the totals of the rows and the columns
(define counts (table-pivot loans "state" "balance" 'count
                            :column-key (lambda (b) (round-to-nearest b 300)) :row-total #t :column-total #t))
(table-column-names counts)                                   ; => ("state" "0.0" "300.0" "600.0" "total")
(table-column counts "state")                                 ; => #("CA" "NY" "TX" "total")
(table-column counts "300.0")                                 ; => #(1 2 0 3)
(table-column counts "total")                                 ; => #(2 2 1 5)
```

#### `(round-to-nearest x step)`
`x`, a number or a vector of numbers, rounded to the nearest multiple of `step`, a number above 0. An exact half rounds to the even multiple, like `round`. The result is
a decimal. For putting numbers in buckets: see `table-pivot`.

```lisp
(round-to-nearest 6.37 0.5)                                   ; => 6.5
(round-to-nearest 123456 50000)                               ; => 100000.0
(round-to-nearest #(1.2 7.9) 5)                               ; => #(0.0 10.0)
```

#### `(table-join left right keys [how] [:key f] [:test predicate])`
Combine the rows of two tables whose key column(s) match. Each output row
is a row of `left` followed by the other columns of the matching `right`
row. `how` is:

- `'inner` (the default) — keep only the `left` rows that have a match;
- `'left` — keep every `left` row; where there's no match, the `right`
  columns are missing (`nan`, or `'()` for strings and dates).

A `left` row that matches several `right` rows appears once for each. The
rows stay in `left`'s order. A `right` column with the same name as a
`left` one gets `_right` added to its name. The typical use is attaching
monthly market data to loan-month rows — see "Monthly time series", in the [library manual](lisp_library_reference.md#monthly-time-series).

```lisp
(define loans (make-table "id" (vector "a" "a" "b") "month" #(1 2 3)))
(define rates (make-table "month" #(1 2) "mortgage_rate" #(6.5 6.25)))
(table-join loans rates "month")   ; => (("id" . #("a" "a")) ("month" . #(1 2)) ("mortgage_rate" . #(6.5 6.25)))
(table-join loans rates "month" 'left)   ; => (("id" . #("a" "a" "b")) ("month" . #(1 2 3)) ("mortgage_rate" . #(6.5 6.25 nan)))
```

Key values match when they are equal. To match some other way — names
that differ in case or punctuation, say — give `:key` or `:test`, below.
The output keeps `left`'s own key values.

#### Matching with `:key` and `:test`
`table-where`, `table-group-by`, and `table-join` match values that are
equal. Each takes two optional keyword arguments, as in Common Lisp, to
match them some other way:

- `:key f` — a procedure of one value, applied to every value before they
  are compared; values that are equal afterward match. In `table-join` it is
  applied to both tables' key columns, in `table-where` to `value` and to
  the column, and in `table-group-by` to the key columns. `f` must return a
  number, a string, or a date (or `'()`, which is missing).
- `:test p` — a procedure of two values that says whether they match: in
  `table-join` it is given a `left` value and a `right` value, in
  `table-where` `value` and then a cell, and in `table-group-by` an earlier
  group's value and a later one's. Use it for matching that isn't "equal
  after changing each value", such as numbers within a tolerance.

Give both and `p` is given what `f` made of the values. A missing value is
never given to `f` or `p`: it matches only another missing value, as it
does without them. With several key columns, every one must match; `p` is
applied to each column in turn.

**Prefer `:key`.** `f` is applied once to each distinct value, and the
matching is still done a column at a time with numpy, so a join of a
500-row table to one of 10,000 distinct names takes about 0.01 seconds.
`p` can only be applied to *pairs* of distinct values — 5,000,000 of them
here — so the same join takes about 18 seconds.

```lisp
(define holdings (make-table "name" (vector "Apple Inc." "Microsoft" "Tesla") "weight" #(7.25 5.8 1.2)))
(define industries (make-table "name" (vector "APPLE INC" "microsoft") "industry" (vector "Tech" "Tech")))
(define (plain name) (string-downcase (regex-replace "[.,]" name "")))   ; ignore case, periods, and commas
(table-join holdings industries "name" :key plain)   ; => (("name" . #("Apple Inc." "Microsoft")) ("weight" . #(7.25 5.8)) ("industry" . #("Tech" "Tech")))
(table-join holdings industries "name" 'left :key plain)   ; => (("name" . #("Apple Inc." "Microsoft" "Tesla")) ("weight" . #(7.25 5.8 1.2)) ("industry" . #("Tech" "Tech" ())))
(table-where holdings "name" "APPLE INC" :key plain)   ; => (("name" . #("Apple Inc.")) ("weight" . #(7.25)))

(define (close? a b) (< (abs (- a b)) 0.05))   ; numbers within 0.05
(table-join (make-table "x" (vector 4.01 5.5)) (make-table "x" (vector 4.0 5.49) "j" #(7 8)) "x" :test close?)   ; => (("x" . #(4.01 5.5)) ("j" . #(7 8)))
```

`table-sort` doesn't take them: it orders values rather than matching them.

#### `(table-describe t)`
A table summarizing each numeric column: how many values are present,
their mean, standard deviation, minimum, 25th percentile (`p25`), median,
75th percentile (`p75`), and maximum. Missing values are skipped; columns
of strings or dates are left out. A quick first look at new data:

```lisp
(table-describe (make-table "id" (vector "a" "b" "c") "balance" #(100 200 300)))   ; => (("column" . #("balance")) ("count" . #(3)) ("mean" . #(200.0)) ("stdev" . #(100.0)) ("min" . #(100.0)) ("p25" . #(150.0)) ("median" . #(200.0)) ("p75" . #(250.0)) ("max" . #(300.0)))
```

#### `(table-profile t)`
A first look at a table you have not seen before: a table with a row for
each column, of any kind. Its columns are the `column`'s name; its `kind`
(`integer`, `float`, `date`, `text`, or `mixed`); how many values are `missing`;
how many `distinct` values there are; for a number, its `mean`, `min`,
`median` and `max` (NaN for other kinds); for dates and text, the `range`
from the lowest to the highest; and the `most common` value, as text.
A column is `integer` if every value that is present is a whole number,
however it is stored: integers with a missing value are kept as floats
(the missing value is NaN) and still count. (A column of floats that all
happen to be whole, such as rates of 5.0 and 6.0, is `integer` too.)
(`table-describe` has more statistics for the numeric columns.)

```lisp
(define t (make-table "balance" #(100 200 300 300) "state" (vector "CA" "NY" "CA" "TX")))
(table-column (table-profile t) "kind")          ; => #("integer" "text")
(table-column (table-profile t) "distinct")      ; => #(3 3)
(table-column (table-profile t) "range")         ; => #("" "CA to TX")
(table-column (table-profile t) "most common")   ; => #("300" "CA")
```

#### `(table-missing t)`
Which columns are missing together. A table with a row for each pattern
of missing values that occurs, the most common first: `missing` names the
columns that are missing in those rows (`none` for the rows that are
complete), `rows` is how many rows have just that pattern, and `percent`
is their share of the table. A missing value is NaN or `'()`.

```lisp
(define t (make-table "a" #(1 nan 3 nan) "b" #(1 nan 3 4)))
(table-column (table-missing t) "missing")     ; => #("none" "a, b" "a")
(table-column (table-missing t) "rows")        ; => #(2 1 1)
```

#### `(table-outliers t [:count n])`
The `n` lowest and `n` highest values (5, unless `:count` says) of each
numeric column, a row for each, to look for values that are wrong or very
different from the rest. The columns are `column`, `side` (`low` or
`high`), `row` (its place in the table, counting from 0), `value`, and
`spread`: how far the value is from the column's median, in interquartile
ranges (from the 25th percentile to the 75th). A spread over 3 is far
from the rest; it is NaN when the quartiles are the same. A value is not
shown as both low and high. Missing values are skipped.

```lisp
(define t (make-table "balance" #(100 110 120 130 140 9000)))
(table-column (table-outliers t :count 1) "side")     ; => #("low" "high")
(table-column (table-outliers t :count 1) "row")      ; => #(0 5)
(table-column (table-outliers t :count 1) "value")    ; => #(100.0 9000.0)
```

#### `(table-correlations t [:max-distinct n])`
How strongly each pair of columns moves together. A table with a row for
each pair, the strongest first (by size, positive or negative): `first`
and `second` are the columns' names, `correlation` is from -1 to 1, and
`rows` is how many rows had a value in both. Numeric columns are compared
as they are. A column of any kind with no more than `n` different values
(5, unless `:max-distinct` says) also has each of its values compared, as
a column `name=value` that is 1 in the rows with that value and 0 in the
others (a one-hot encoding), so that "is the state CA?" can be compared
with a rate. Rows where a column is missing are left out of its pairs. A
pair from the same column (`state=CA` with `state=NY`) is left out, and so
is a pair with no correlation: fewer than two rows in common, or a column
that does not vary in them.

```lisp
(define t (make-table "x" #(1 2 3 4 5 6) "y" #(2 4 6 8 10 12)
                      "color" (vector "red" "red" "red" "blue" "blue" "blue")))
(define c (table-correlations t))
(table-column c "first")         ; => #("x" "x" "x" "y" "y")
(table-column c "second")        ; => #("y" "color=blue" "color=red" "color=blue" "color=red")
(table-column c "rows")          ; => #(6 6 6 6 6)
```

#### `(table-cluster t columns k [:name text] [:scale bool] [:seed n])`
Groups the rows of a table that look alike, and adds a column that says which
group each row is in. `columns` is the name of a column, or a list of names, to
compare rows by, and `k` is how many groups to make. The groups are found by
*k-means*: each row is a point whose coordinates are its values in those
columns, and the groups are found by giving each row to the nearest group
center, moving each center to the average of its rows, and repeating until no
row changes group. It is tried 10 times from different starting centers, and
the grouping with the rows closest to their centers is kept.

The new column is called `cluster` (unless `:name` says), and holds the numbers
1 to `k`, with 1 the group with the most rows. A row missing a value in any of
the columns is in no group: its value is NaN. Each column is first put on the
same scale (average 0, standard deviation 1), so that a column of dollars does
not count for more than a column of rates; `:scale #f` compares the values as
they are. `:seed` (0, unless given) is any whole number: the same seed gives
the same groups again. To see what the groups are like, stratify the new
column with `stratify`, or take each group's averages with `table-group-by`.

```lisp
(define loans (make-table "balance" #(100000 110000 105000 900000 950000 920000 940000)
                          "rate"    #(3.0 3.1 2.9 7.0 7.2 6.9 7.1)))
(table-column (table-cluster loans (list "balance" "rate") 2) "cluster")   ; => #(2 2 2 1 1 1 1)
```

### Structs

See `defstruct`, under "Structs" in "Special forms and standard macros", above, for the
type-specific `make-<name>`/`<name>-<slot>`/`<name>-<slot>-set!`/`<name>?`/
`copy-<name>` names it generates. `struct?`, `struct-ref`, `struct-set!`,
`struct-type-name` and `struct-slot-names` work generically on any struct instance, by
slot-name symbol, without needing to know its specific type; `call-method`
and `call-super` (below) are a different kind of generic tool, for the "lambda in a slot"
dispatch pattern struct inheritance enables — see their own entries. To use
*all* of an instance's slots inside a body as plain variables, see
`with-struct`, under "Structs" in "Special forms and standard macros", above
— it's a special form (it needs the struct's runtime slot list to know which
names to bind), so it's documented there rather than here.

#### `(struct? x)`
`#t` for an instance of any `defstruct`-defined type.

```lisp
(defstruct point x y)
(struct? (make-point :x 1 :y 2))     ; => #t
(struct? 5)                          ; => #f
```

#### `(struct-ref s slot-name)`
Returns the value of `s`'s `slot-name` slot (a symbol, e.g. `'x`). Raises
`LispError` if `s` isn't a struct, or has no such slot.

```lisp
(defstruct point x y)
(define p (make-point :x 1 :y 2))
(struct-ref p 'x)              ; => 1
```

#### `(struct-set! s slot-name value)`
Mutates `s`'s `slot-name` slot in place. Same error conditions as
`struct-ref`. Returns `'()`.

```lisp
(struct-set! p 'x 99)
(struct-ref p 'x)              ; => 99
```

#### `(struct-type-name s)`
Returns `s`'s struct type's name, as a symbol (e.g. `'point`).

```lisp
(struct-type-name p)           ; => point
```

#### `(struct-slot-names s)`
The names of `s`'s slots, as symbols, in the order of its type: the slots of the type it includes first. With `struct-ref` and
`struct-set!`, a program can go through the slots of a struct of any type, such as to copy one struct's slots into another
(`deal-load!`, in the CMO manual, does that).

```lisp
(struct-slot-names p)          ; => (x y)
(map (lambda (slot) (struct-ref p slot)) (struct-slot-names p))   ; => (99 2)
```

#### `(call-method accessor instance arg...)`
Calls the value stored in whichever slot `accessor` reads off `instance`
— `accessor` is a struct accessor **function value** (e.g. `animal-speak`,
evaluated normally, not quoted), not a symbol naming one — passing
`instance` as that value's own first argument, followed by any `arg`s.
`(call-method animal-speak d)` is exactly `((animal-speak d) d)`, just
without writing `d` twice; an ordinary function, so `instance` is only
ever evaluated once, same as any other function call.

**Putting a lambda in a slot, together with struct inheritance (see
`defstruct`, above), gives single-dispatch virtual-function-style
polymorphism** — `call-method` is the "method call" syntax for it. A
function written purely in terms of a *parent* type's accessor
automatically picks up a *child*'s override when handed a child instance,
because the accessor just reads whatever is actually stored in that slot
on the instance it's given:

```lisp
(defstruct animal (name "unknown") (speak (lambda (self) "...")))
(defstruct (dog (:include animal (speak (lambda (self) "Woof!")))))
(defstruct (cat (:include animal (speak (lambda (self) "Meow!")))))

(define (make-noise a) (call-method animal-speak a))  ; only ever mentions `animal`

(make-noise (make-dog))        ; => "Woof!"
(make-noise (make-cat))        ; => "Meow!"
(make-noise (make-animal))     ; => "..."          -- the un-overridden default
```

This genuinely dispatches per-instance (works through a mixed list of
animals, one call site, no `dog`/`cat`-specific code anywhere), but there's
no implicit "self" — you always pass `instance` by hand, as above. An override
that wants to build on its parent's version, rather than replace it, calls
`call-super`, below.

#### `(call-super accessor instance arg...)`
From a method that overrides a slot's default, calls the method the *parent*
type has for that slot — what the slot would hold had the child not
overridden it — with `instance` and any `arg`s, as `call-method` would.
`accessor` is the child's **own** accessor for the slot: `dog-speak`, in
`dog`'s override of `speak`. It says both whose override this is and which slot,
so the parent is found from where the override is written, not from the type
of `instance`. That matters with more than two levels of inheritance: a
`puppy` that includes `dog` includes `animal`, and `dog`'s override, running on
a `puppy`, calls `animal`'s version, not its own again.

```lisp
(defstruct animal (name "unknown")
  (speak (lambda (self) (string-append (animal-name self) " makes a sound"))))
(defstruct (dog (:include animal
                  (speak (lambda (self) (string-append (call-super dog-speak self) ", woof"))))))
(defstruct (puppy (:include dog
                    (speak (lambda (self) (string-append (call-super puppy-speak self) ", yip"))))))

(call-method animal-speak (make-animal :name "Rex"))   ; => "Rex makes a sound"
(call-method animal-speak (make-dog :name "Rex"))      ; => "Rex makes a sound, woof"
(call-method animal-speak (make-puppy :name "Rex"))    ; => "Rex makes a sound, woof, yip"
```

The parent's version is the parent type's default for the slot, evaluated by
`call-super` in the environment where the parent's `defstruct` was evaluated:
a `lambda`, or the name of a function, as above. A default that can only be
worked out from the other slots of a particular instance (`(f (make-speaker
name))`) can't be called this way, and `call-super` says so; and a `lambda` in
a default is a function of its own arguments, with no access to the other
slots' variables. It is an error if the type has no parent, if the slot is new
in the child (the parent has nothing to call), if the parent has no default for
it, or if `instance` isn't an instance of the type of `accessor`. A method
given to a single instance (`(make-dog :speak f)`) can call `(call-super
dog-speak self)` too: it goes to `dog`'s parent.

#### `(defgeneric name (parameter...) [documentation])`, `(defmethod name ((parameter type) parameter...) body...)`
Generic functions, as in Common Lisp: a function whose **method** is chosen by the type of its first argument. `defmethod` adds
a method for a struct type (made by `defstruct`), written like a function whose first parameter says its type,
`((shape circle) ...)`. Calling the function runs the method for the type of the first argument; if it has none, the method for the type
that its type includes (see `defstruct`), and so on up. A method for the type `t`, or whose first parameter has no type, is for any other
argument, and the last resort. The other parameters are a function's, with `&optional`, `&key` and `&rest`. If no method
applies, the error says what the function has methods for.

```lisp
(defstruct shape (name "shape"))
(defstruct (circle (:include shape)) (r 1))
(defstruct (square (:include shape)) (side 1))

(defmethod area ((s circle)) (* 3 (circle-r s) (circle-r s)))
(defmethod area ((s square)) (* (square-side s) (square-side s)))

(area (make-circle :r 2))                  ; => 12
(map area (list (make-circle) (make-square :side 5)))   ; => (3 25)
(generic-function-methods area)            ; => (circle square)
```

A function's methods are added one at a time, each next to its own type, and the function is made by the first `defmethod`, or by
`defgeneric`, which says so and may say what the parameters are and what it is for. `defgeneric` of a function that is generic
leaves it, with its methods, as it is; of a function that is not (a stand-in that `lazy-load` made, say), it makes it generic.
`defmethod` of a function that is not generic is an error. A method is found by the *name* of the type, so a type defined again
keeps its methods.

**`(call-next-method)`**, in the body of a method, calls the method for the type that this one's type includes, with the arguments
this method was given, or with others if it is given some (all of them: `(call-next-method s 10)`). **`(next-method-p)`** is `#t` if there
is such a method. They are the way that a method builds on the one it extends:

```lisp
(defmethod label ((s shape)) (string-append "shape " (shape-name s)))
(defmethod label ((s circle)) (string-append "circle, " (call-next-method)))
(label (make-circle :name "c"))            ; => "circle, shape c"
(label (make-square :name "q"))            ; => "shape q"
```

**A type that is meant to be included** can say which generic functions every type that includes it must have a method of:
`(defstruct (figure (:required-methods surface)) ...)`. Making an instance, with `make-<type>` or as `#S(...)`, is then an error unless each
of them has a method for its type, of its own or of a type it includes, or one for any argument (`t`), and the error says which is missing.
So the type `figure` itself cannot be made, and a new kind of figure cannot be made until its `surface` is defined: the check is when an
instance is made, not at the `defstruct`, because the methods are defined after it. The requirement is inherited: a type that includes
`figure` and names its own `:required-methods` needs both.

```lisp
(defstruct (figure (:required-methods surface)) (name "figure"))
(defstruct (disc (:include figure)) (r 1))
(defmethod surface ((f disc)) (* 3 (disc-r f) (disc-r f)))
(surface (make-disc :r 2))                 ; => 12
(defstruct (tile (:include figure)) (side 1))
(catch-error (make-tile) (message) message)     ; => "make-tile: a tile needs a method of surface (the defstruct of figure says so, with :required-methods), and surface has none for tile or a type it includes: define one first, (defmethod surface ((x tile) ...) ...)"
```

`(generic-function? f)` is `#t` for a generic function, and `(generic-function-methods f)` lists the types it has methods for, in the
order they were defined (`t` is the method for any argument). A generic function is called like any function, and can be passed
to `map`; a method that calls itself or another in tail position runs in constant stack space.

This is one way to have behavior that depends on a type; the other, in the sections above, is a function held in a slot, called with
`call-method`, which can be different for each instance. Methods keep the type's data (its slots) to data, and the functions
together by what they are for: use them when a number of types each have their own version of several functions.

### Dates

#### `(date year month day)`
Builds a date. Raises `LispError: date: invalid date: ...` for an invalid
calendar date (month 13, Feb 30, etc.).

```lisp
(date 2024 3 15)               ; => 2024-03-15
```

A date can also be written as it prints, `2024-03-15`: the reader reads a word written year-month-day as that date (see "Words that
are dates"), so a date that is printed, or written to a file with `write-to-string`, reads back as a date.

#### `(date-year d)`, `(date-month d)`, `(date-day d)`
Integer accessors.

```lisp
(date-year (date 2024 3 15))   ; => 2024
(date-month (date 2024 3 15))  ; => 3
(date-day (date 2024 3 15))    ; => 15
```

#### `(date->string d)`
Converts to an ISO-format string, `"YYYY-MM-DD"`.

```lisp
(date->string (date 2024 3 15))    ; => "2024-03-15"
```

#### `(string->date s)`
Parses a `"YYYY-MM-DD"` string into a date. Raises `LispError:
string->date: invalid date string ... (want YYYY-MM-DD)` for any other
format or an invalid date.

```lisp
(string->date "2024-03-15")    ; => 2024-03-15
```

#### `(date-add-days d n)`
A new date `n` days after `d` (negative `n` goes earlier).

```lisp
(date-add-days (date 2024 3 15) 10)    ; => 2024-03-25
```

#### `(date-add-years d n)`
The date `n` years after `d` (or before, if `n` is negative). February 29
becomes February 28 in a year that isn't a leap year. `d` may be a vector
of dates. For months, see `date-add-months`, under "Monthly time series", in the [library manual](lisp_library_reference.md#monthly-time-series).

```lisp
(date-add-years (date 2024 2 29) 1)    ; => 2025-02-28
(date-add-years (date 2024 2 29) 4)    ; => 2028-02-29
```

#### `(days-between d1 d2)`
The actual number of days from `d1` to `d2` (negative if `d2` is earlier).
Either may be a vector of dates. For a day count basis such as 30/360, see
`day-count`, under "Day counts and cash flows", in the [library manual](lisp_library_reference.md#day-counts-and-cash-flows); for whole months,
`months-between`, under "Monthly time series", in the [library manual](lisp_library_reference.md#monthly-time-series).

```lisp
(days-between (date 2024 1 31) (date 2024 3 1))    ; => 30
(days-between (date 2024 1 1) (vector (date 2024 2 1) (date 2025 1 1)))   ; => #(31 366)
```

#### `(date-end-of-month d)`
The last day of `d`'s month. `d` may be a vector of dates.

```lisp
(date-end-of-month (date 2024 2 10))   ; => 2024-02-29
```

#### `(date-day-of-week d)`
The day of the week: 1 for Monday through 7 for Sunday. `d` may be a
vector of dates.

```lisp
(date-day-of-week (date 2026 9 28))    ; => 1
```

### The clock

(In `lisp_clock.py`.) What time it is, and waiting until a later time —
for example, to check something every hour.

A **time** is a list `(year month day hour minute second)`, in local
time, as `current-time` returns it: `(2026 9 28 14 37 5)` is 2:37:05 pm on
September 28, 2026. Wherever a time is expected, the hour, minute, and
second may be left off (they're then 0), and a date means midnight at its
start. Because a time is an ordinary list, `first`, `second`, `fourth`,
and the rest take it apart: `(fourth (current-time))` is the hour.

#### `(current-time)`, `(today)`
The time now, as a list, and today's date.

```lisp
(current-time)                 ; => e.g. (2026 9 28 14 37 5)
(today)                        ; => e.g. 2026-09-28
```

#### `(time-add time seconds)`, `(seconds-between time1 time2)`
`time-add` is the time `seconds` after `time` (before, if it's negative);
an hour is `(* 60 60)` seconds, and a day `(* 60 60 24)`.
`seconds-between` is the number of seconds from `time1` to `time2`.

```lisp
(time-add '(2026 12 31 23 59 30) 45)                       ; => (2027 1 1 0 0 15)
(time-add '(2026 9 28) (* 60 60 36))                       ; => (2026 9 29 12 0 0)
(seconds-between '(2026 9 28 14 0 0) '(2026 9 28 15 30 0))  ; => 5400
```

#### `(time->string time)`
The time as text, for a log or a report.

```lisp
(time->string '(2026 9 28 14 37 5))    ; => "2026-09-28 14:37:05"
```

#### `(next-time hour [minute second])`
The next time the clock will read `hour:minute:second` (on a 24-hour
clock): today, if that's still to come, otherwise tomorrow.

```lisp
(next-time 9 30)               ; => e.g. (2026 9 29 9 30 0), if it's already past 9:30 today
```

#### `(sleep seconds)`, `(sleep-until time)`
`sleep` waits `seconds` (a fraction is fine); `sleep-until` waits until
the clock reaches `time`, and returns at once if it already has. Both
return `'()`. `sleep-until` looks at the clock at least once a minute while
it waits, so it still wakes on time if the computer was asleep in between.

In a **Jupyter notebook** the cell keeps running while it waits, and what
it displays appears as it goes; Kernel → Interrupt stops it. At the
**console**, Ctrl-C stops it.

**Checking something every hour.** A loop that does the check, then
sleeps until the top of the next hour:

```lisp
; The next time the clock is on the hour.
(define (next-hour)
  (let ((now (current-time)))
    (time-add (list (first now) (second now) (third now) (fourth now) 0 0)
              (* 60 60))))

(define (check-rates)
  (let ((sofr (table-column (fred-table creds "SOFR" :cache-hours 0) "SOFR")))   ; (0: not a saved copy)
    (display (format "{}  SOFR {:.2f}%\n"
                     (time->string (current-time))
                     (vector-ref sofr (- (vector-length sofr) 1))))))

; Every hour, on the hour, for the next 8 hours:
(loop repeat 8
      do (check-rates)
         (sleep-until (next-hour)))
```

For every day at 9:30 am, use `(sleep-until (next-time 9 30))` instead;
for "an hour after this check finished", `(sleep (* 60 60))`.

### Charting

`plot-chart`, `plot-histogram`, `plot-panels`, and `plot-map` build a chart
and hand it to a Jupyter cell (drawn there) or the console (a plain text
summary). Only the most recently
plotted chart is remembered, which is what `save-chart` saves to a file.
`plot-chart` draws any number of series, each with its own X values, as
symbols, lines, bars, or filled areas, and with a line fitted to a series
by regression (`:fit`); `plot-histogram` and `plot-panels` are built on
it. (`plot-map` is under "Maps", in the [library manual](lisp_library_reference.md#maps).)

#### `(plot-chart series [options])`
Several series on one chart, each with its own X values, drawn with any
combination of symbols, a line, bars, and a filled area. `series` is a
list, with one entry for each series:

```text
(list name x y [series options])
```

- `name` is what the legend calls the series.
- `x` and `y` are vectors (or lists) of the same length.
- A point whose X or Y is missing (`'()` or NaN) is left out. A line goes
  from the point before it to the point after it, so a quarterly column in
  a monthly table (NaN in the other months) still draws as a line.

**How the X values line up.** All the series share one X axis, so their
X values must be of one kind:

- **Dates** are placed on a calendar. Monthly, quarterly, and annual series
  line up by date: a quarter dated April 1 sits under the April point of a
  monthly series.
- **Numbers** are placed on a number line, as in a scatter plot.
- **Text** values are categories, such as state names. They are placed
  evenly, in the order they first appear, across all the series. If there
  are more than 6, their labels are slanted.

A series' line connects its points from left to right.

**Series options.** Any combination of these. With none of `:symbol`,
`:line`, `:bars`, and `:fill`, a series is a line.

| Option | Values |
|---|---|
| `:symbol` | a name: `"circle"`, `"square"`, `"triangle"`, `"diamond"`, `"down-triangle"`, `"plus"`, `"x"`, `"star"`, `"dot"`. `#t` means the next one in that order (the first series gets a circle, the second a square, ...). `#f` (the default) means none. |
| `:line` | `#t` (solid), `"solid"`, `"dashed"`, `"dotted"`, `"dash-dot"`, or `#f` (none) |
| `:bars` | `#t` for bars from 0 to each Y: up and down, or across on a horizontal chart. A series with bars can have only one Y for each X. |
| `:fill` | `#t` fills the area between the series and 0 (an area chart). A vector or list of values, one for each X, fills the band between the series and those values: a high–low range, or a confidence band around a fitted line. A point is left out where one of these values is missing. The fill is see-through, so what's behind it shows. |
| `:labels` | `#t` prints each value on the chart: at the end of each bar (in the middle, for stacked bars), or above each point. They're written in the axis's `:y-format`, if it has one. Otherwise, numbers from 100 up are whole numbers with commas, and smaller ones have three significant digits. A format (see `:y-format`) writes them that way. |
| `:color` | any matplotlib color: `"red"`, `"navy"`, `"#1f77b4"`, ... The default is the next color in matplotlib's cycle. The series' symbols, line, bars, and fill are all this color. |
| `:line-width`, `:symbol-size` | this series' own, in place of the chart's |
| `:fit` | `"linear"` draws the straight line fitted to the series by least squares (`linear-regression`); `"lad"`, by least absolute deviation (`lad-regression`), which a few outliers barely move; and `"logistic"` the S-shaped curve of a logistic regression (for Y values between 0 and 1), as a dashed black line named for the series and the fit. The X values must be numbers or dates. For a model with more than one predictor, see `model-report` and `model-predict` |
| `:secondary` | `#t` puts the series on the secondary axis, which has its own scale. That axis is on the right, or at the top of a horizontal chart. Use it for a series whose values are on a very different scale from the others, such as a rate beside amounts in dollars. The legend adds "(right)" or "(top)" to the series' name. |

**Chart options**, after the series:

| Option | Default | What it does |
|---|---|---|
| `:title` | none | The chart's title |
| `:x-label`, `:y-label`, `:secondary-label` | none | Labels for the axis of X values, the axis of Y values, and the secondary axis. On a horizontal chart, they label the same values, which are then on the other sides. |
| `:legend` | `#t` | `#t` shows the series' names wherever they fit best. A place puts them there: `"upper left"`, `"upper right"`, `"lower left"`, `"lower right"`, `"upper center"`, `"lower center"`, `"center left"`, `"center right"`, `"center"`, `"right"`, or `"best"`. `#f` shows no legend. |
| `:bars` | `"grouped"` | How the bars of different series at the same X are arranged: side by side (`"grouped"`, in the order of the series), or on top of one another (`"stacked"`). A stack builds up from 0 with the positive values and down from 0 with the negative ones. |
| `:bar-width` | `0.8` | The share of the room between neighboring X values that the bars at one X take, together |
| `:line-width` | `1.8` | Lines' width, in points |
| `:symbol-size` | `6` | Symbols' size, in points |
| `:grid` | `#t` | Faint grid lines |
| `:horizontal` | `#f` | `#t` turns the chart on its side. The X values go down the side, the first at the top, and the Y values go across. Bars go across, which leaves room for many bars and long category names. |
| `:width`, `:height` | 6 by 4 in a notebook, 8 by 6 saved | The chart's size, in inches. A horizontal chart of categories is made tall enough for every label: 1.5 inches plus a quarter inch for each category, unless `:height` says otherwise. `save-chart` uses this size unless it's given one. |

**The axis of X values.**

| Option | What it does |
|---|---|
| `:x-min`, `:x-max` | Where the axis starts and ends: dates or numbers, like the X values. Give either one, or both. To show just part of a long series, such as the last five years, give `:x-min`. |
| `:x-format` | For X values that are numbers: how their ticks are written, as with `:y-format`. Without it, they're written as matplotlib writes them (so years stay 2024, not 2,024). |

**The axes of Y values.** These options set up the primary axis. The
same options starting `:secondary-` instead of `:y-` set up the secondary
axis.

| Option | Default | What it does |
|---|---|---|
| `:y-min`, `:y-max` | fit the data | Where the axis starts and ends. Give either one, or both. |
| `:y-log` | `#f` | `#t` gives the axis a log scale, on which equal ratios are equal distances. A series on that axis must have only values above 0. |
| `:y-ticks` | chosen to fit | A number: about that many ticks, at round numbers (multiples of 1, 2, 2.5, or 5 times a power of 10). A list: ticks at just those values. |
| `:y-format` | plain numbers | How the ticks are written: a template like `format`'s, with `{}` where the number goes, such as `"${:,.0f}"` for `$150,000`, `"{:.0%}"` for `5%`, or `"{:,.0f}k"`. Or just a spec, as `display-table` takes, such as `",.0f"` or `".1%"`. A spec for whole numbers (`",d"`) rounds the values. |

Without `:y-format`, ticks are labeled with plain numbers, with commas:
`1,500` and `0.25`, never `1.5e3`. On a log scale, the ticks are at
round numbers too. The first sequence that gives no more ticks than
wanted (8, unless `:y-ticks` says) is used:

1. 1, 2, 3, 5, 10, 20, 30, 50, ...
2. 1, 2, 5, 10, ...
3. 1, 3, 10, 30, ...
4. powers of 10, or every second or third power of 10, and so on.

When the range is too narrow for three of these (such as 130 to 335),
the ticks are ordinary round numbers: 150, 200, 250, 300.

**Reference lines, shading, and notes.** These options mark the chart. A
label is optional; it's written in small print beside the line, or at the
top of the shading. A color is optional too: lines are dark gray and
dashed, and shading is light gray.

| Option | What it does |
|---|---|
| `:x-lines` | Lines across the chart at X values: an event, such as a policy change. A list of entries, each an X value or a list (x [label [color]]). |
| `:y-lines`, `:secondary-lines` | Lines across the chart at Y values: a target, a threshold, or an average. A list of entries, each a number or a list (y [label [color]]). |
| `:shade` | Shaded spans of X: recessions, or a forecast period. A list of entries, each a list (from to [label [color]]). For categories, the shading covers every category from `from` to `to`, inclusive. |
| `:notes` | Text with an arrow pointing at a point. A list of entries, each a list (x y text), with y on the primary axis. The text goes toward the middle of the chart from its point, so it stays inside. |

Every entry list here holds a list, even if there's only one entry:
`:y-lines (list (list 2 "target"))`. Written `:y-lines (list 2 "target")`,
it would be two lines, at 2 and at `"target"` (which isn't a number).

**Bars and lines.** The room for the bars at one X is the smallest gap
between neighboring X values that have bars. Quarterly bars are as wide
as a quarter allows, even with monthly points on the same chart.

- Grouped bars sit side by side, even when some are on the secondary axis.
- Stacked bars stack separately on each axis.
- A line is drawn at 0 on an axis with bars, unless the axis has a log scale.
- When the secondary axis has bars, the primary axis is drawn in front, so
  its lines aren't hidden behind them.

Returns `'()`.

```lisp
; A monthly line over grouped quarterly bars, from one BLS table
(define t (bls-series creds '("unemployment-rate" "productivity" "employment-cost-index")))
(define dates (table-column t "date"))
(plot-chart (list (list "unemployment rate" dates (table-column t "unemployment-rate") :symbol "dot")
                  (list "productivity growth" dates (table-column t "productivity") :bars #t))
            :title "Jobs and productivity" :y-label "percent")

; Stacked bars by category, labeled in dollars, with their total as a dashed line
(define states #("New York" "Texas" "California"))
(plot-chart (list (list "wages" states #(60000 50000 70000) :bars #t :labels #t)
                  (list "other income" states #(15000 12000 20000) :bars #t :labels #t)
                  (list "total" states #(75000 62000 90000) :line "dashed" :symbol "diamond" :color "black"))
            :bars "stacked" :legend "upper left" :y-format "${:,.0f}")

; Two scales: payrolls in thousands, the unemployment rate in percent
(define jobs (bls-series creds '("nonfarm-payrolls" "unemployment-rate") :start-year 2019))
(plot-chart (list (list "payrolls" (table-column jobs "date") (table-column jobs "nonfarm-payrolls"))
                  (list "unemployment rate" (table-column jobs "date") (table-column jobs "unemployment-rate")
                        :secondary #t))
            :y-label "thousands" :secondary-label "percent" :secondary-min 0)

; An area chart with a recession shaded, a line at 4%, and a note
(plot-chart (list (list "unemployment" (table-column jobs "date") (/ (table-column jobs "unemployment-rate") 100)
                        :fill #t :line #t))
            :shade (list (list (date 2020 2 1) (date 2020 4 30) "recession"))
            :y-lines (list (list 0.04 "4%")) :y-format "{:.0%}"
            :notes (list (list (date 2020 4 1) 0.148 "14.8% in April 2020")) :legend #f)

; A fitted line with a band around it
(define x #(1 2 3 4 5 6))
(define fit #(2.0 3.1 4.0 5.2 5.9 7.1))
(plot-chart (list (list "range" x (- fit 0.8) :fill (+ fit 0.8) :color "gray")
                  (list "fit" x fit :line #t :symbol #t)))

; Fifty states, across, richest at the top; a log scale for prices since 1950
(define states (table-sort (census-profile creds "state:*") "median-household-income" #t))
(plot-chart (list (list "median income" (table-column states "name")
                        (table-column states "median-household-income") :bars #t))
            :horizontal #t :y-ticks 5 :y-format "${:,.0f}" :legend #f)
(define cpi (bls-series creds "cpi-nsa" :start-year 1950 :annual #t))
(plot-chart (list (list "CPI" (table-column cpi "date") (table-column cpi "cpi-nsa"))) :y-log #t)
```

#### `(plot-histogram data [options])`
How many values fall in each range ("bin") of values, drawn as a bar for
each bin. `data` is a vector or list of numbers, for one histogram. Or it
is a list of groups to compare, each a list (name values [series
options]); their bars share the bins, side by side, or stacked with
`:bars "stacked"`. Missing values are left out.

| Option | Default | What it does |
|---|---|---|
| `:bins` | chosen by numpy | How many bins, of equal width, from the smallest value to the largest. Or a list of the bins' edges: `(list 0 10 20 50)` is 0 to 10, 10 to 20, and 20 to 50. (Bars of unequal bins are as wide as the narrowest bin.) |
| `:percent` | `#f` | `#t` gives each bin's share of the group's values, in percent, in place of its count |
| `:x-min`, `:x-max` | the values' range | The range the bins cover. Values outside it aren't counted, though they still count toward `:percent`'s total. |

It takes every `plot-chart` chart option too, such as `:title`,
`:x-label`, `:x-format`, `:y-log`, `:horizontal`, and `:x-lines`. The
bars touch (`:bar-width` is 1), the legend is shown only when there are
groups, and the Y axis is labeled `count` or `percent`. Returns `'()`.

```lisp
(define counties (census-profile creds "county:*" :within "state:*"))
(plot-histogram (table-column counties "median-household-income") :bins 30
                :x-format "${:,.0f}" :x-lines (list (list 80000 "US median")))
(plot-histogram (list (list "2023" returns-2023) (list "2024" returns-2024))
                :bins (list -0.1 -0.05 0 0.05 0.1) :percent #t)
```

#### `(plot-panels panels [options])`
Several charts, one above another, sharing one X axis: a price over its
volume, or several economic series over the same years. `panels` is a
list with one entry for each panel, from the top. Each entry is a list
(series [options]), just as `plot-chart` takes them. A panel can have
anything a `plot-chart` can (its own `:title`, `:y-label`, `:y-log`,
`:secondary` series, `:y-lines`, `:notes`, ...), except what belongs to
the shared X axis or the whole figure. A panel's option given to
`plot-panels` is every panel's, unless a panel says otherwise:
`:legend #f` there means no panel has a legend. These are `plot-panels`'
own options:

| Option | Default | What it does |
|---|---|---|
| `:title` | none | The figure's title, above every panel |
| `:x-label` | none | The X axis's label, under the bottom panel |
| `:x-min`, `:x-max`, `:x-format` | | As for `plot-chart`, for every panel |
| `:x-lines`, `:shade` | none | As for `plot-chart`, drawn on every panel (a panel can add its own) |
| `:heights` | equal | The panels' heights, relative to one another: `(list 2 1)` makes the top panel twice as tall as the bottom one |
| `:width`, `:height` | 2.5 inches a panel, plus 1 | The figure's size, in inches |

The panels' X values must all be the same kind; for categories, every
panel has every panel's categories, in the same places. The X axis's
labels are shown once, under the bottom panel. Returns `'()`.

```lisp
(define t (bls-series creds '("cpi-nsa" "unemployment-rate" "nonfarm-payrolls") :start-year 2005))
(define dates (table-column t "date"))
(plot-panels (list (list (list (list "CPI" dates (table-column t "cpi-nsa"))) :y-log #t :title "Prices")
                   (list (list (list "unemployment" dates (table-column t "unemployment-rate") :fill #t))
                         :y-label "percent")
                   (list (list (list "payrolls" dates (table-column t "nonfarm-payrolls"))) :y-label "thousands"))
             :heights (list 2 1 1) :legend #f
             :shade (list (list (date 2007 12 1) (date 2009 6 30) "recession")
                          (list (date 2020 2 1) (date 2020 4 30))))
```

#### `(save-chart filename [width height dpi])`
Renders the most recently plotted chart to a standalone image file. Format
is inferred from `filename`'s extension (`.png`, `.pdf`, `.svg`, and
anything else matplotlib recognizes). `width`/`height` default to the
chart's own size (`plot-chart`'s `:width` and `:height`) or else `8.0`/
`6.0` (inches); give `'()` for either to keep its default while giving
`dpi`, which defaults to `150.0`. Needs matplotlib. Raises `LispError` if nothing
has been plotted yet this session, if matplotlib isn't installed, or on any
file-write failure. Returns `'()`.

```lisp
(plot-chart (list (list "squares" prices squares)))
(save-chart "chart.png")
(save-chart "chart.pdf" 10.0 7.5 300)   ; larger, higher-DPI PDF
```

### Displaying tables

#### `(display-table table [formats] [:max-rows n])`
Shows a table, with a heading for each column, numbers right-aligned and
text left-aligned, and nothing in a cell whose value is missing (NaN, or
`'()`). `table` is a table (see "Tables") or a list of rows (see
`table-rows`). Where it appears depends on where you are: in a **Jupyter
notebook**, a rendered table, in the notebook's own font but with every digit the same width, so that the digits of a column line up; at the
**console** or in a script, a text table. Returns `'()`. Headings and text
appear just as they are, `$`, `*`, `_`, and `|` included (a notebook's
Markdown would otherwise read them as a formula, emphasis, or a new cell).

`formats` says how to lay out each column's values: a list of
`(column-name spec)`, where `spec` is written the way `format` and
`format-value` write one (see "Formatting numbers and text"): `",.2f"` for
commas and two decimals, `".1%"` for a percentage, `","` for a whole number
with commas. A column with no format shows its values as `display` would. A
format for a column the table doesn't have isn't used, so one list of
formats can serve every view of the same data.

**Leaving out a column.** A column whose format is `hide` isn't shown:
`'(("shape" hide))` leaves out a map's outlines, say, without changing the
table or making another one. So is a column with no format at all: `'(("shape"))`
is the same as `'(("shape" hide))`, and a list of formats can leave
columns out by naming them.

**How many rows.** It shows the first 20 rows, and a note if there are
more. `:max-rows n` shows the first `n` instead, and `:max-rows #f` every
row. It comes after the formats, if there are any.

```lisp
(define loans (make-table "id" (vector "a" "b" "c")
                          "balance" #(125000 98000.5 250000)
                          "rate" #(0.0625 0.0575 0.07)))
(display-table loans '(("balance" ",.2f") ("rate" ".3%")))
```

prints, at the console,

```
id     balance    rate
--  ----------  ------
a   125,000.00  6.250%
b    98,000.50  5.750%
c   250,000.00  7.000%
```

and

```lisp
(display-table loans '(("id" hide) ("balance" ",.2f") ("rate" ".3%")) :max-rows 2)
```

prints

```
   balance    rate
----------  ------
125,000.00  6.250%
 98,000.50  5.750%
(the first 2 of 3 rows -- :max-rows shows more)
```

To show the columns in another order, use `table-select`; to show other
rows, `table-filter`, `table-tail`, or `table-slice`.

#### `(table-markdown table [formats])`
The table as the text of a Markdown table, the one a notebook's `display-table` shows: a line of headings, a line that aligns
the columns (`---:` for numbers, `:---` for text), and a line for each row, with `formats` as `display-table` takes them,
every row, and the characters Markdown would read as something else backslashed. It is a string, for `display-markdown`, a
file, or a report (`:markdown` in `report.lsp`).

```lisp
(display (table-markdown (make-table "a" #(1 2) "b" (vector "x" "y")) '(("a" ",.1f"))))
```

writes

```
| a | b |
|---:|:---|
| 1.0 | x |
| 2.0 | y |
```
`display-table` has no knowledge of `defstruct` columns or any other
structure; `lib/column_engine.lsp` is a small example library, built on
`defstruct` and `&key`, that registers named `column` structs (each with
its own `decimals` slot — e.g. `0` for a dollar amount, `4`-`6` for an
interest rate/CPR/SMM column), calculates them row-by-row in dependency
order, and shows them with `display-table` for you — demonstrated
end-to-end in `sofr_floating_rate_example.lsp`. Inside a column's
formula, `(lag NAME n [default])` is column `NAME`'s value `n` rows back;
for a row before the first one (or past the last, with a negative `n`),
it's `default` — or an error saying so, if no default was given. For
example, `(lag balance 1 original_balance)` reads the previous row's
balance, and the original balance on the first row.

#### `(display-markdown string)`
Shows `string` as Markdown. In a Jupyter notebook (the `morris_lisp`
kernel) it renders as real Markdown — tables, headings, bold — so a cell
can build a Markdown table with `string-append` and display it neatly.
Anywhere else (console, `redirect-output`) the raw Markdown text is
written as ordinary output, which is still readable. Returns `'()`. In a
notebook, text between two `$` signs is a formula; write `\$` for a
dollar sign. (`display-table` does that, and the like for `*`, `_`, and
Markdown's other special characters, for you.)

```lisp
(display-markdown
  (string-append "| name | value |\n"
                 "|---|---|\n"
                 "| a | 1 |\n"
                 "| b | 2 |\n"))
```

#### `(display-html html [text])`
Shows `html`, a string of HTML, in a Jupyter notebook (the `morris_lisp`
kernel), where it can be anything a web page can show: colors, pictures,
a layout of its own. Anywhere else (console, `redirect-output`),
`text` is written instead -- the same thing without HTML -- or, if there's
no `text`, the HTML itself. Returns `'()`. `chess.lsp` draws its board
this way: in a notebook, as a table of light and dark squares with large
pieces; at the console, as lines of text.

```lisp
(display-html "<span style=\"color:red; font-size:20px\">Stop</span>" "Stop")
```

#### `(file-to-notebook [path [notebook]])`
Writes a Jupyter notebook with each top-level form of a Lisp file in its own code cell, so a file can be read, changed and run one
form at a time. **None of the forms is run.** Each cell has the form's text exactly as the file has it, comments and layout included.
`path` is a string (relative to the current directory, or found on `LISP_PATH`, as `load` finds one); without it, a file dialog asks
for the file, and a cancelled dialog writes nothing and returns `'()`. `notebook` is the new notebook's name, relative to the current
directory; without it, the notebook is the file's name with `.ipynb`. A notebook that is there already is not written over: give the
new one another name. The whole file is read first, so a syntax error stops it before anything is written.

The notebook is written in the morris_lisp kernel's format. In a notebook, the call shows a link, "Open sample.ipynb", which opens the
new notebook in a new tab, and the call returns its path. Outside a notebook (at the console), it says where the file was written.

A comment on a line of its own above a form goes with that form; a comment at the end of a form's line stays with it; comments after
the last form are left out.

```lisp
(file-to-notebook "deal_example.lsp")                  ; writes deal_example.ipynb here, one cell for each form
(file-to-notebook "deal_example.lsp" "deal_cells.ipynb")
```


### Widgets in a notebook

In a Jupyter notebook (the `morris_lisp` kernel) a program can show **widgets**: sliders, buttons, drop-down lists, text boxes and
the rest of [ipywidgets](https://ipywidgets.readthedocs.io), which the user works with the mouse, and a **grid** that the user
edits a table in ([ipydatagrid](https://github.com/bloomberg/ipydatagrid)). Moving a slider or clicking a button calls a Lisp
function, which can work something out and show the result. The packages are `ipywidgets` and, for the grid, `ipydatagrid`
(`pip install ipywidgets ipydatagrid`). A widget can be made and changed anywhere, but only a notebook can show one.

A widget is a value that you pass to the functions below. A cell whose value is a widget shows it, as in a Python notebook;
`display-widget` shows one from the middle of a cell.

```lisp
(define years (widget-slider 1 30 :value 15 :description "years"))
(define out (widget-output))
(widget-on-change years "value"
                  (lambda (n) (display (format "{} years is {} months\n" n (* 12 n))))
                  :output out)
(display-widget (widget-column years out))
```

Moving the slider writes into `out`, the place on the page that `:output out` names. A function that a widget calls has no cell
to write to, so what it displays (with `display`, `display-table`, a chart) would be lost without an output widget to put it in;
the report of an error in it goes there too, and nothing stops. Without `:output` it goes to the notebook's log.

#### The common widgets
These are in `lib/widgets.lsp`, and are one call each. Each takes `:on-change f`, a function called with the new value, and
`:output out` for what `f` displays. `:description` is the label beside the widget.

| Call | Makes |
|---|---|
| `(widget-slider low high [:value v] [:step 1] [:description "label"])` | a slider: whole numbers if `low`, `high` and `:step` are whole, and decimals if not. The function is called when it is let go, or all the while it moves with `:continuous-update #t` |
| `(widget-button "label" f [:output out] [:button-style "primary"])` | a button that calls `(f)`; the style is `"primary"`, `"success"`, `"info"`, `"warning"`, `"danger"` or `""` |
| `(widget-dropdown options [:value v])` | a drop-down list of the `options`, a list of strings or numbers |
| `(widget-checkbox [:value #f])` | a check box, whose value is `#t` or `#f` |
| `(widget-text [:value ""] [:placeholder ""])` | a box to type in; the function is called when the user presses Enter |
| `(widget-output)` | a place on the page for what functions display |
| `(widget-column w1 w2 ...)`, `(widget-row w1 w2 ...)` | the widgets one above the other, or side by side |

#### `(make-widget class [:name value ...])`
Makes any widget of ipywidgets: `class` is its name, as a string, and the attributes come as keywords (`:button-style` is
ipywidgets' `button_style`). This is how the rest are made, such as `"FloatText"`, `"DatePicker"`, `"ToggleButtons"`,
`"Tab"`, `"HTML"`, `"Image"` or `"Layout"`; see ipywidgets' list of widgets for what each has. A list becomes a list (`:children
(list a b)`), `'()` an empty one where `None` is not allowed, a hash table a dictionary (for `:style`), a symbol or a keyword its
name. A class or an attribute that isn't there is an error that suggests the nearest.

```lisp
(define box (make-widget "FloatText" :value 2.5 :description "rate"))
(widget-get box "value")                   ; => 2.5
(widget-set! box "value" 3.0)
(widget-get box "value")                   ; => 3.0
```

#### Reading, changing and reacting
- `(widget-get w "attribute")` is what the widget holds: a slider's `"value"`, a drop-down's `"options"`, a box's `"children"`.
  Strings come back as strings, lists as lists, `None` as `'()`.
- `(widget-set! w "attribute" value)` changes it; the notebook shows the change, and a function that `widget-on-change` gave
  for that attribute is called.
- `(widget-on-change w "value" f [:output out] [:context x])` calls `(f new-value)` whenever the attribute changes, whoever
  changed it.
- `(widget-on-click button f [:output out] [:context x])` calls `(f)` at each click.
- `(widget-capture out thunk)` calls `(thunk)` with what it displays going into the output widget `out`, and returns its value.
  `(widget-clear out)` empties an output widget.
- `(widget-link a "value" b "value")` keeps two widgets' attributes the same, in the browser: moving one slider moves the other.
- `(widget-close w)` takes it off the page. `(display-widget w)` shows it, below the cell.

**`:context x`**, on any of the functions that register a function (`widget-on-change`, `widget-on-click`, `grid-on-edit`,
`grid-on-click`), is passed to it as its last argument, so that one function can serve several widgets and tell which called
it: `(widget-on-click a f :context "a")` and `(widget-on-click b f :context "b")` call `(f "a")` and `(f "b")`. Without
`:context` the function is called without it. (A function that is written inside the call can also just use the variables
around it. The common widgets of `lib/widgets.lsp` take `:on-change`, which has no context.)

A function that a widget calls runs when the notebook is idle, one at a time, in the same environment as the cells: it sees the
variables the cells define, and can define or change them, which the next cell sees.

#### Asking what to do: `widget-actions`
`(widget-actions pages :on-go f [:buttons buttons] [:style "tabs"] [:button "Go"] [:heading ""])` makes a **panel** of questions that sits inline in
the notebook: a tab (or, with `:style "accordion"`, a section) for each thing the user might do, with the fields that thing needs
and a button to press when ready. It is one widget, so it goes in a column with others, and hides and shows like any widget. When a
button is pressed, `(f title answers)` is called with the title of its page and the answers on that page, as a list of
`(field-name . value)`. What `f` displays appears under the tabs, in an output widget the panel has of its own, and is cleared
at the next press; an error in `f` is reported there. A page can have **several buttons**, with `:buttons`, a list of `(label . f)`, each
function called as `:on-go` is, instead of `:on-go` and `:button`: the last is the main one, and every button is as wide as its label.

`pages` is a list, each page `(title item ...)`. An item is a **field**, `(name kind label default [options])`, or a string, which
is a line of text that explains the fields. The kinds of field are `number` (a decimal), `integer`, `text`, `textarea` (several lines of
text), `checkbox` (the value is `#t` or `#f`) and `dropdown` (a choice from the `options`, a list of strings or numbers).

```lisp
(define panel
  (widget-actions
    (list (list "Floater cap" "The most the coupon can reach."
                (list "cap"   'number "Cap %" 8.5)
                (list "index" 'dropdown "Index" "SOFR" (list "SOFR" "Term SOFR")))
          (list "PAC bands"
                (list "low"  'integer "Lower band (PSA)" 100)
                (list "high" 'integer "Upper band (PSA)" 300)))
    :heading "<b>Tranche A-1</b>"
    :on-go (lambda (action answers) (display (list action answers)))))
```

Pressing **Go** on the first page, as it is, displays `("Floater cap" (("cap" . 8.5) ("index" . "SOFR")))`. The functions that
go with a panel:

- `(widget-actions-heading panel "<b>Tranche B</b>")` changes the line of HTML above the tabs: what the panel is about.
- `(widget-actions-set! panel "Floater cap" "cap" 9.2)` puts a value in a field of a page: a default that depends on what was chosen.
- `(widget-actions-answers panel "Floater cap")` is what is in the fields of a page now, as the button would give it.
- `(widget-actions-select panel "PAC bands")` brings a page to the front.
- `(widget-actions-clear panel)` empties what the buttons have displayed under the tabs.
- `(widget-actions-button-label! panel 1 "Change the split")` changes the label of a button (the first is number 0) on every page: for a panel that is used for
  two things, such as adding something and changing it.
- `(widget-visible panel #f)` hides a widget (`#t` shows it again).

To make the choice of a row of a table start it, put the panel under the grid and have the click change it:

```lisp
(define chosen '())
(define grid (table-grid tranches :editable #f))
(grid-on-click grid
  (lambda (column row value)
    (set! chosen row)
    (widget-actions-heading panel (format "<b>Tranche {}</b>" (vector-ref (table-column tranches "name") row)))
    (widget-visible panel #t)))
(widget-visible panel #f)
(widget-column grid panel)
```

`widget-tag` and `widget-set-tag!` (below) are how a panel finds its fields: any Lisp value can be attached to a widget this way.
`notebooks/widgets_example.ipynb` has a worked example, a grid of tranches with a panel for what to do with the one clicked.

#### A form for a function: `define-form`
`(define-form form-name function-name [field ...])` defines a function, `form-name`, that makes a **form** for calling
`function-name`: a box for each of its parameters, a **Calculate** button, and under them what the function prints and what
it returns when the button is pressed. A cell whose value is the form shows it:

```lisp
(define-form tax-form nyc-income-taxes)
(tax-form)
```

The boxes come from the function's parameters (`function-parameters`), and are labeled with their names (hyphens as spaces):

| The parameter | Its box |
|---|---|
| a name that ends in `?` | a check box, not checked |
| any other with no default | a number, 0 |
| an `&optional` or `&key` parameter | a check box, a whole number, a number, or a line of text, as its default is; a default that is an expression is worked out first, and if it is something else (or can't be worked out, as when it names a library's variable before the library is loaded), the parameter is left out and the function uses its own default |
| an `&rest` parameter | left out |

A field, `(name kind label default [options])` as `widget-actions` has them, takes the place of the box for the parameter of that
name, to give it a label, a default, or another kind:

```lisp
(define-form tax-form nyc-income-taxes
  (regular-income number "Wages and interest" 200000)
  (married? checkbox "Married, filing jointly" #t))
```

Under the button are two places for output. The first has what the function prints or shows as it runs (`display`, `print`,
`display-table`, a chart), and the report of an error in it. The second, under it, has what the function returns: a table if it
is a table or an association list (a list of `(name . value)`, as `nyc-income-taxes` returns), otherwise as `display` shows it,
and nothing if it returns `'()` (a function that only prints). So the result starts on a line of its own even when what the
function printed doesn't end with a newline. The function is looked up each time the form
is made, so it can be defined, or changed, after the form. `(function-form f "name" [fields] [:button "Calculate"])` makes the
form itself, the widget, for a function that has no name.

#### Attaching a value to a widget
`(widget-set-tag! w value)` attaches any Lisp value to a widget, and `(widget-tag w)` gives it back (`'()` if there is none). The
notebook doesn't see it; it is for a function that is given the widget to find what it needs.

#### A slider over a column: `column-slider`
`(column-slider table column draw [:value v] [:description s] [:preload #f])` makes a slider over the distinct values of
the table's `column`, in order (numbers, dates, or text; missing values are left out): the lowest at the left end, the
highest at the right, and above it the column's name (or `:description`) and the value it is at. Below it is what `(draw rows value)`
shows for the rows that have the value the slider is at: `draw` gets those rows, as a table, and the value, and can plot,
display, and print. The slider starts at the first value, or at `:value`.

What `draw` shows is kept, so going back to a value doesn't draw it again. With no more than 50 values, all are drawn when
the slider is made, so the picture follows the slider as it is dragged (that takes a while for big charts, such as maps);
with more, or with `:preload #f`, each is drawn the first time the slider comes to it.

```lisp
(define sales (make-table "year" #(2022 2022 2023 2023) "region" #("east" "west" "east" "west") "amount" #(5 7 6 9)))
(column-slider sales "year" (lambda (rows year) (display-table rows)))
```

Draw every value on the same scale, or a change of scale will look like a change in the numbers. A map colored by the
rows' column (`:data` and `:fill`) does this by itself: its color scale runs from the lowest to the highest value of that
column in the whole table, unless `:fill-min` and `:fill-max` say otherwise. On a chart, give `:y-min` and `:y-max`. For a map that changes with the year, see "Population and economic
statistics on maps" in the library manual.

#### Editing a table: `table-grid`
`(table-grid table [:editable #t] [:renderers ((column renderer) ...)] [:name value ...])` gives a grid of the table that the user can edit by double-clicking a cell,
and sort and filter by the column headings. The other attributes of ipydatagrid's `DataGrid` are keywords, such as `:base-row-size 30`,
`:selection-mode "cell"` or `:layout`. The whole table is sent to the browser, so a grid is for thousands of rows, not
millions (`table-head`, `table-filter` show the rows of interest; more than 100,000 is an error). A grid is as tall as its rows, up to
15 of them (it scrolls after that), unless it is given a `:layout`, and each column is as wide as its heading and the text of its first
thousand rows (ipydatagrid's own `:auto-fit-columns #t` fits the headings only, and cuts off a cell that is longer; a `:column-widths`,
a hash table of column name to pixels, is used as it is).

**The keyboard.** A cell is chosen by a click, and typing a letter or a digit then begins to change it. JupyterLab does not know that a grid is something to type in
(it is drawn on a canvas), so its own keyboard shortcuts could run for what is typed there, or at a button beside the grid: a digit makes the cell a heading, `m` a
Markdown cell, `dd` takes it away, and the grid is gone. A widget that has a grid is therefore shown, in a notebook, with a small script (`GRID_KEYBOARD_SCRIPT` in
`lisp_jupyter.py`, shown as an output of the cell, with no text) that tells JupyterLab that its shortcuts are not for anything in that widget, and gives the keyboard to
a grid that is clicked in. It is run once in a page, and a notebook that is not trusted does not run it.

- `(grid-table grid)` is the table as it is now: the table the grid was made from, with the cells the user changed made new. A cell
  that was not changed keeps its value exactly, and each column keeps its type (a column of whole numbers stays one, and a
  decimal one stays decimal). A cell that has become something its column can't hold is an error that says which (`column
  balance, row 0: "lots" is not a number`). A date column is edited as text, `2026-03-07`; a cleared number is missing.
- `(grid-on-edit grid f [:output out] [:context x])` calls `(f column row value)` each time the user changes a cell: the
  column's name, the row's place in the table (from 0), and the new value; and `x` after them, if there is a `:context`.
- `(grid-on-click grid f [:output out] [:context x])` calls `(f column row value)` each time the user clicks a cell of the
  table (not a heading): the column's name, the row's place in the table, and the value in the cell. Clicking is also how a cell is
  chosen to be edited, so an edit is a click too. The row is the cell's place in the table you made the grid from, whatever
  order the user has sorted the grid into (and the same goes for `grid-on-edit`).
- `(grid-set-table! grid table)` shows another table in the grid, or the same one again to undo the edits. A grid that is as tall as its rows
  becomes as tall as the rows of the new table, and one with the columns as wide as their text has them as wide as the text of the new one.
  A column of bars has the scale of the numbers of the new table (see below).

**Bars and charts in a column.** `:renderers` is a list of `(column renderer)`, which says how to draw a column.
`(bar-renderer [:max m] [:color c] [:show-text #f] [:width pixels])` draws each number of a column as a horizontal bar, with the number on it (unless `:show-text` is `#f`).
All the bars of a column are on **one scale**: the biggest number of the column is as long as the cell, and the others in proportion, or, with `:max`, a number of `m` is. The
cells are still the numbers, which `grid-table` gives back as they were. `(html-renderer [:width pixels])` draws a column whose cells are HTML text, and
`(sparklines series [:width 100] [:height 18] [:color c] [:max m] [:fill #f])` makes the text of a little chart for each of the vectors of numbers in `series`, a list of them: an
`<svg>` of a line, and the area under it unless `:fill` is `#f`. It returns a vector with a text for each, to put in a column of the table. The charts are on **one scale**, too:
the numbers go from 0 to the biggest of them all (or `:max`), and the months from the first to the last of the longest vector, so that a smaller vector is a lower chart, and a shorter one a
shorter chart. A vector with no numbers has an empty cell. A chart is drawn in the width and height given, so that the cell is as tall as the rows are (20 pixels, to begin
with: `:height` is a little less).

```lisp
(define tranches (make-table "tranche" (vector "A" "B" "C") "balance" #(60000000.0 30000000.0 10000000.0)))
(define with-charts
  (table-add-column tranches "balance by month"
                    (sparklines (list (vector 6.0 4.0 2.0 0.0) (vector 3.0 3.0 3.0 1.0) (vector 1.0 1.0 1.0 1.0)))))
(table-grid with-charts :renderers (list (list "balance" (bar-renderer :color "#2ca02c"))
                                         (list "balance by month" (html-renderer :width 110))))
(vector-length (table-column with-charts "balance by month"))     ; => 3
```

```lisp
(define loans (make-table "id" (vector "a" "b" "c") "balance" #(100000 200000 300000) "rate" #(0.05 0.06 0.055)))
(define grid (table-grid loans))
(define out (widget-output))
(grid-on-edit grid (lambda (column row value) (display (format "{} of loan {} is now {}\n" column row value))) :output out)
(widget-column grid out (widget-button "Show the table" (lambda () (display-table (grid-table grid))) :output out))
```

`notebooks/widgets_example.ipynb` is a notebook that uses all of this: a mortgage payment worked out as sliders move, and a table
of loans edited in a grid.

### Input / output

#### `(command-line-arguments)`
The words after the script's name on the command line, as a list of
strings: `("KO" "6")` for `python3 lisp_interpreter.py script.lsp KO 6`
(see "Running it"). `'()` if there are none, and at the console and in Jupyter.

```lisp
(command-line-arguments)        ; => ()
```

#### `(display x)`
Writes `x`'s display form (strings unquoted, e.g. `hello` not `"hello"`) to
the current output — a notebook cell, the console, or a `redirect-output`
file, whichever is currently active — with no trailing newline. Returns
`'()`.

```lisp
(display "hello") (newline) (display 42)
```
prints:
```
hello
42
```

A string inside a list or vector is shown the way you'd type it: in
quotes, with a backslash before any quote mark or backslash in it. The
REPL shows a result the same way. Newlines and tabs inside a string are
shown as they are.

```lisp
(display (list "CA" "say \"hi\""))
```
prints:
```
("CA" "say \"hi\"")
```

#### `(newline)`
Writes a single newline to the current output. Returns `'()`.

```lisp
(display "a") (newline) (display "b")   ; prints a, then a newline, then b
```

#### `(print x)`
Like `display`, but with a trailing newline.

```lisp
(print "one line")
(print "another")
```
prints:
```
one line
another
```

#### `(read-line [prompt])`
Shows `prompt` (if given), waits for the user to type a line, and returns
it as a string, without the newline. At the end of the input (Ctrl-D at a
terminal, or the end of a file piped in) it returns `#f`. It works at the
console REPL, in batch mode (reading standard input), and in a Jupyter
notebook, where the notebook shows a box to type the line in.

```lisp
(define name (read-line "Your name? "))
(display (format "Hello, {}.\n" name))
```

#### `(write-text-file path text [append?])`, `(read-text-file path)`
`write-text-file` writes the string `text` to the file at `path` (a leading `~`
is your home folder), replacing what was there, or adding to the end of it if
`append?` is `#t`. `read-text-file` gives the whole file back as one string. Both
raise an error if the file can't be written or read.

```lisp
(write-text-file "notes.txt" "first\n")
(write-text-file "notes.txt" "second\n" #t)
(read-text-file "notes.txt")       ; => "first\nsecond\n"
```

#### `(file-exists? path)`, `(list-files [path])`
`file-exists?` is whether there is a file, or a folder, at `path`. `list-files`
is what is in the folder at `path` (the current one, unless given), as a list of
paths in alphabetical order, each ready to give to `read-text-file` or
`read-csv`. A folder's ends with a `/`. The last part of `path` can be a pattern,
in which `*` is any characters. Files whose names begin with a dot are left out,
and a folder that doesn't exist is an error.

<!-- not run by the tests: they need the file that the example before writes -->
```lisp
(file-exists? "notes.txt")         ; => #t
(file-exists? "no-such-file.txt")  ; => #f
(list-files "note*.txt")           ; => ("notes.txt")
```

#### `(parse-json text)`, `(json-text value [:indent n])`, `(read-json-file path)`, `(write-json-file path value [:indent n])`
JSON, read as Lisp data and written from it. Read: an object becomes a hash
table with string keys, an array a list, `true`/`false` `#t`/`#f`, and
`null` `'()` (as `http-get-json` reads JSON from the web). Written: a hash
table becomes an object; a struct, an object of its slots; a table (a list
of `(name . vector)` columns), an object with an array for each column; a
list or vector, an array; a string, symbol or keyword (without its colon),
a string; a date, a string such as `"2026-12-03"`; `nan` and the
infinities, `null`. A dotted pair such as `(key . value)` can't be written:
for an object, use a hash table. `:indent n` puts each item on a line of its
own, indented `n` spaces a level; without it, the JSON is on one line.
`write-json-file` replaces what was in the file, and returns `'()`.

```lisp
(define settings (parse-json "{\"rate\": 0.05, \"symbols\": [\"SPY\", \"TLT\"]}"))
(hash-table-ref settings "symbols")                     ; => ("SPY" "TLT")
(json-text (list 1 "two" 'three (date 2026 1 2) #t))    ; => "[1, \"two\", \"three\", \"2026-01-02\", true]"
(write-json-file "settings.json" settings :indent 2)
(hash-table-ref (read-json-file "settings.json") "rate")   ; => 0.05
```

#### `(load "path.lsp")`
Reads and evaluates every top-level form in the file at `path`, in the
**same** (calling) global environment, so its `define`s/`defmacro`s become
available afterward exactly as if you'd typed them yourself. Returns
`'()`. This is the same mechanism the interpreter uses at startup to
auto-load `macros_init.lsp`, `loop.lsp`, and `init.lsp`.

Unless `path` is absolute, `load` looks for it in the current directory,
then in each directory in the `LISP_PATH` environment variable (separated
by colons, as in `PATH`), then in the interpreter's `lib` and `examples`
directories, and loads the first one it finds. If there's none, the error
says where it looked.

```lisp
(load "column_engine.lsp")     ; from lib/: defstruct column, register-column, ... now defined
```

#### `(require "path.lsp")`
Loads the file as `load` does (it is looked for in the same places), unless it has been loaded already in this session -- by `load`,
by `require`, or by the first call of a `lazy-load` function of it -- and then does nothing. It is for a library that needs
another, so that the second does not load the first again: loading a file again defines its structs again, as new types, and what was
made of the old ones (a deal, a list of spreads) is not one of them. The libraries in `lib/` use it for the libraries they need.
Returns `'()`.

```lisp
(require "option_spreads.lsp")     ; the first time: loads it. After that, or after a call of one of its functions: nothing
```

#### `(redirect-output "path.txt" [append?])`
Retargets everything `display`/`newline`/`print` write (and the console's
chart-summary text) from the console, or a notebook cell, to the given
file, until `reset-output` switches back. Opens in overwrite mode by
default; pass `#t` for `append?` to append instead. If a prior
`redirect-output` is still active, its file is closed first (redirecting
twice in a row doesn't leak a file handle). Flushes after every write, so
output survives even if the script errors out before `reset-output`.

```lisp
(redirect-output "run.log")
(display "this goes to run.log, not the console")
(reset-output)
(display "back to the console")
```

#### `(reset-output)`
Undoes `redirect-output`: closes whatever file is currently open (if any)
and returns to writing to the console, or the notebook cell. Safe to call even if no
redirect is active.

#### `(load-csv filename [headings] [:text columns] [:skip rows] [:missing texts] [:separator char])`
(In `lisp_csv.py`.) Reads a CSV file into a table (see "Tables") — a list
of `(name . vector)` columns, the same shape `sqlite-query` returns. Every
column and every row is kept. Each column becomes:

- a vector of **numbers**, if every non-blank value is a number (integers
  if they all are); a blank is `nan`;
- a vector of **dates**, if every non-blank value is a date written
  `YYYY-MM-DD` or `MM/DD/YYYY` (the American order US government data
  uses); a blank is `'()`;
- otherwise a vector of **strings**; a blank is `'()`.

`headings` says what the columns are called: `#t` (the default), the first row of the file names them; `#f`, the file has no row of
names, and they're named `Column1`, `Column2`, ...; or **a list of strings**, the names to use, which the file has no row of (so its first
row is data). To use names of your own *instead of* the ones a file has, give the list and `:skip 1`, which leaves out the row of the old
ones. A row with more values than there are columns is an error, and so are more names than the widest row has values; a row with fewer
values is padded with blanks. The names must differ, and `:text` names a column by its new name.

**Another separator.** A file that has a character other than a comma between the values of a line, a vertical bar, a semicolon or
a tab, is read with `:separator`, a string of one character: `"|"`, `";"`, or `"\t"` for a tab. A value in quotation marks may have the
separator in it, as a value of a comma-separated file may have a comma, and a comma in a file that has another separator is only a character:

```lisp
(load-csv "pipes.csv" :separator "|")
(load-csv "rates.tsv" (list "date" "rate") :separator "\t")      ; a tab, and the names to use
```

**Codes that look like numbers.** A zip code, a FIPS code, an account
number: digits, but not numbers. Read as numbers, `08701` becomes `8701`,
and the zero can't be put back in general. `:text` names the columns to
keep as strings, as written, whatever they look like -- one name, or a
list of them:

```lisp
(define z (load-csv "zillow_zips.csv" :text '("RegionName")))   ; zips: "08701", not 8701
(define d (load-csv "no_header.csv" #f :text "Column1"))
```

```lisp
(load-csv "rates.csv" (list "date" "rate"))            ; no row of names in the file: these are the names
(load-csv "rates.csv" (list "date" "rate") :skip 1)    ; replace the names that the file has
```

A blank is `'()`, as in any column of strings, and a name that isn't one
of the file's columns is an error (it's probably misspelled). Every other
column is read as above. (It isn't guessed from the values, such as a
leading zero: a file of only western states' zips has none, so the same
column would be numbers from one file and strings from another -- and
joining numbers to a column of zip strings matches nothing.)

**Notes above the header, and "NA".** Agencies' files often start with a few
lines of notes, and write a missing number as `NA` (or `N/A`, or `.`) -- which,
read as it is, would make the whole column strings. `:skip` leaves out the rows
above the header: a number of them (a blank line is a row), or the text the
header row's first cell is, which keeps working if the notes change length.
`:missing` -- a text, or a list of them -- names what is read as a blank:

```lisp
; notes.csv:   "Not an official release, and it may change."
;              (a blank line)
;              Date,2y,10y
;              2026-10-09,4.77,NA
(define y (load-csv "notes.csv" :skip "Date" :missing "NA"))    ; the 10y of the day is nan, not "NA"
```

```lisp
(define pools (load-csv "synthetic_mbs_pools.csv"))
(table-column-names pools)
(define cpr (table-column pools "cpr"))
(define incentive (table-column pools "rate_incentive_pct"))
(plot-chart (list (list "CPR" incentive cpr :symbol #t)))

(define d2 (load-csv "no_header.csv" #f))   ; no header row -> Column1, Column2, ...
```

#### `(write-columns-csv filename pairs)`
Writes a table to a CSV file. `pairs` is a table — a list of
`(name . vector)` — or a list in which some entries are
`(name vector decimals)`, to round that column to `decimals` places:
header row = names, one data row per index, numbers rounded to
`decimals` when given (plain numeric CSV cells — `12346`, not `"12,346"`
— since this is for a spreadsheet or another program, not for on-screen
reading; a `decimals` of `0` writes a plain integer, not `12346.0`). A
missing value (`nan` or `'()`) is written as an empty cell, and a column
shorter than the longest one is padded with empty cells. Any table can be
written this way, and `load-csv` reads the file back into the same table.
Returns `'()`. `column_engine.lsp`'s `write-csv` wraps this for a list of column
structs directly — see that function and `sofr_floating_rate_example.
lsp`'s `(write-csv "sofr_floating_rate_example.csv" *columns*)` call.

```lisp
(write-columns-csv "out.csv" (list (list "rate" #(0.0435 0.041) 4) (cons "prices" #(10 20))))
```

#### `(set-slide-types notebook [style [output]])`
Sets the **slide type** of every cell of a Jupyter notebook, for a slideshow of it: presented live in JupyterLab (with the
`jupyterlab-deck` extension), or made into a reveal.js page with `notebook-to-slides`. It is the notebook itself that is changed, so you
keep one notebook: the cells, their outputs and everything else in it stay as they were. `notebook` is the notebook's path, a string.
`style` is a symbol:

- `each-cell` (the default): every cell is a slide of its own.
- `by-heading`: a markdown cell that begins with `# ` starts a slide, one that begins with `## ` or more `#`s a sub-slide (shown
  below the slide, down the screen), and every other cell stays on the slide before it. The first cell always starts a slide.

Each cell's type is stored as Jupyter's own slide-type setting does (the cell's `slideshow` metadata), so it can be changed by hand
afterwards, a cell at a time, in the property inspector on the right of JupyterLab. The call returns the notebook's path.

If the notebook is open in JupyterLab, JupyterLab does not see the change until it is reloaded from the disk: **save the notebook first**
(if it has changes of its own), run `set-slide-types`, then choose *File, Reload Notebook from Disk*. (Without that, the next save from
JupyterLab would write its own copy, without the slide types, over the changed one.)

Given `output`, a string, the notebook is left as it is and a **copy** with the slide types is written there instead, which is not written
over a file that is there; in a notebook, the call shows a link that opens the copy in a new tab.

```lisp
(set-slide-types "talk.ipynb")                               ; every cell of talk.ipynb a slide
(set-slide-types "talk.ipynb" 'by-heading)                   ; headings start the slides
(set-slide-types "talk.ipynb" 'by-heading "show.ipynb")      ; the same, in a copy, show.ipynb
```

#### `(notebook-to-slides notebook [output [theme [font]]])`
Makes a slideshow of a Jupyter notebook, a reveal.js page that works **with no internet connection**. `notebook` is the notebook's path,
a string, whose cells have slide types (see `set-slide-types`). The page is `output`, or else the notebook's name with `.slides.html`. The
files it needs, reveal.js and the two small scripts that load it, go in a folder beside it, named like the page with `_files` added:
**copy both** to show the slideshow on another computer. Neither is written over what is there. Open the page in a browser; the arrow
keys, space, `s` (speaker notes), `o` (an overview of the slides) and `f` (full screen) work as they do in any reveal.js slideshow. The
notebook is not run: the outputs it has when it is saved are what the slides show, charts and tables included. A page can't draw a widget
(the grids of `deal-builder`, say) or run a script, and what such an output saves is only a line of text that describes it, so these are left out of
the slides, and the call says how many: present live, with the deck, to see them. The call says where it
wrote the page, and returns its path.

`theme` is `white` (the default), `black` or `serif`: reveal.js's other themes load their fonts from the internet. `font` is the name of a
font installed on this computer, a string, for the slides' text and headings; code stays in its own. `"Architects Daughter"` gives a more
informal look, as it does in the charts. The font's file is copied into the folder beside the page, so that the slideshow shows it on another
computer too; if the font isn't installed here, the page still names it, and shows it only where it is installed (the call says so). The first time, download
the files that the slideshow needs, which come from the places that publish them (reveal.js 4.0.2 from the npm registry, and require.js 2.1.10
and jQuery 2.0.3 from cdnjs, each checked against the hash its publisher gives); run this where `lisp_interpreter.py` is:

```bash
python3 tools/get_slide_files.py
```

They are kept in `slides_support/` there, which git ignores.

```lisp
(set-slide-types "talk.ipynb" 'by-heading)
(notebook-to-slides "talk.ipynb")               ; writes talk.slides.html and talk.slides_files/
(notebook-to-slides "talk.ipynb" "show.html" 'black)
(notebook-to-slides "talk.ipynb" "show.html" 'white "Architects Daughter")   ; an informal look
```

**Presenting live, from the notebook.** The JupyterLab extension `jupyterlab-deck` shows a notebook as a slideshow where it is, using the
same slide types, so a cell can be run or changed during the talk, and a widget (the grids of `deal-builder`) stays alive on its slide. It
needs no internet connection. Its own manual is at https://github.com/deathbeds/jupyterlab-deck. The steps:

1. Install it once, with `pip install jupyterlab-deck jupyterlab-fonts`, and restart JupyterLab.
2. **Set the slide types** in your notebook, with `(set-slide-types "talk.ipynb" 'by-heading)` (and reload the notebook, as above), or one
   cell at a time, with the property inspector (the gear icon in the right sidebar, *Slide Type*). It is the same notebook that you
   work in and present from, so a change you make to it is in the slideshow too. (To keep your notebook as it is, make a copy to present
   from with `(set-slide-types "talk.ipynb" 'by-heading "show.ipynb")`; the copy does not follow later changes to the original, and what
   you run during the talk changes the copy's outputs.)
3. Open the notebook to present, and run it, so that its outputs are what you want on the slides.
4. **Start the deck:** click the deck icon in the notebook's toolbar, or run *Start Deck* from the command palette.
5. **Move** with the arrow keys: left and right between slides, down into the sub-slides under a slide, up to come back. Space goes forward
   (down, or else right) and shift-space back. Shift-enter runs the cell on the slide and moves on.
6. **Stop** with the deck icon again, or *Stop Deck* in the command palette.

The menus and the status bar are hidden while it runs; hover over the sidebars and the notebook toolbar to bring them back. The slide types:

| type | on the slide |
|---|---|
| `slide` | starts a new slide |
| `subslide` | starts a slide below the one before it, reached with the down arrow |
| `fragment` | appears when you advance, on the slide |
| `-` | stays on the slide, under the cell before it |
| `skip` | is not shown |

Until any cell has a slide type, all of the notebook's cells show as one scrolling stack.

#### `(display-svg svg [text])`
Draws the picture that `svg`, a string `"<svg ...>...</svg>"`, describes, by itself in the output of a Jupyter notebook's cell. The
notebook keeps it as a picture (of type `image/svg+xml`), not as part of a page, as `display-html` would. Anywhere else (console,
`redirect-output`), `text` is written instead, or, if there's no `text`, a line that says there is a picture. Returns `'()`.

The string must be well-formed XML whose outermost element is `<svg>`: an error says what is wrong if it is not. A declaration
(`<?xml ...?>`) or a comment before the `<svg>` is left out, and the SVG namespace, `xmlns="http://www.w3.org/2000/svg"`, is
added if the element has none, since a browser needs it to draw an SVG as a picture. To save the picture as a file, write the
string with `write-text-file`, to a name that ends in `.svg`.

```lisp
(display-svg "<svg width=\"120\" height=\"60\"><circle cx=\"30\" cy=\"30\" r=\"25\" fill=\"teal\"/><text x=\"65\" y=\"35\">teal</text></svg>"
             "a teal circle")
```

### Saving variables

`save-variables` saves variables in a file, and `load-variables` defines
them again later: in the same session, or after the notebook's kernel has
restarted. The file is JSON, which any program can read (Python's `json`,
pandas, a text editor), and loading one runs no code.

#### `(save-variables path name... [:leave-out-procedures #t])`
Saves each named variable's value in the JSON file at `path` (replacing
the file, if there is one), and returns the names. It's a macro, so the
names aren't quoted: it saves both the names and the values.

```lisp
(define rates #(0.05 0.06))
(define loans (make-table "id" (vector "a" "b") "balance" #(100 90)))
(save-variables "work.json" loans rates)          ; => (loans rates)
```

It can save numbers (`nan` and `inf` included), strings, symbols,
keywords, `#t` and `#f`, lists, vectors, tables, dates, hash tables,
structs, and regression models, and any of those inside another. It can't
save a procedure, which holds its environment, not just data. Nor can it
save a SQLite connection, or a map's outlines (`census-shapes` reads them
again quickly). Trying to is an error naming the variable, and nothing is
written.

**A struct's procedures.** A struct with a procedure in a slot, such as
the `f` of `(defstruct account (money 0.0) (f (lambda (x) (* x 3))))`, can
be saved with `:leave-out-procedures #t`. The slots that hold procedures
are left out of the file, and `load-variables` gives them their defaults.
So a struct whose procedure wasn't its slot's default gets the default
back, not its own. A procedure anywhere but in a struct's slot is still an
error.

```lisp
(defstruct account (money 0.0) (f (lambda (x) (* x 3))))
(define savings (make-account :money 100.0))
(save-variables "accounts.json" savings :leave-out-procedures #t)   ; => (savings)
```

#### `(load-variables path)`
Defines each variable saved in the file again, at the top level (even
when it's called inside a function), and returns their names. Nothing is
defined unless every value can be read. A file that isn't in the current
directory is looked for where `load` looks for one (in `LISP_PATH`, then in
`lib/` and `examples/`), so a library can keep a saved model beside it.

```lisp
(load-variables "work.json")                      ; => (loans rates)
```

A struct is made by its constructor, `make-NAME`, as `defstruct` has
defined it, so run the `defstruct` first. A slot that isn't in the file
gets its default, just as `make-NAME` gives it: a procedure left out by
`:leave-out-procedures #t`, or a slot the `defstruct` has gained since. (A
default can use the slots before it, such as `(fee (* balance 0.01))`.) A
saved slot that the struct type no longer has is an error. A table's rows
(see `table-rows`) need no `defstruct`.

```lisp
(defstruct account (money 0.0) (f (lambda (x) (* x 3))))
(load-variables "accounts.json")                  ; => (savings)
((account-f savings) 2)                            ; => 6, from the default
```

- A vector comes back stored the same way: whole numbers stay whole numbers, and decimals are stored in the precision in
  force when the variables are loaded.
- Values are saved as copies. Two variables that held the same list hold
  two equal lists after loading. A list or struct that holds itself can't
  be saved.
- A table of 200,000 rows and four columns takes about a second to save
  and a second to load, in an 11 MB file. For tables of millions of rows,
  `sqlite-write-table` (see "SQLite", in the [library manual](lisp_library_reference.md#sqlite)) is faster and smaller.

**The file.** JSON has fewer kinds of values than Lisp, so a value JSON
has no kind for is written as an object that says what it is:

| Lisp | JSON |
|---|---|
| `42`, `2.5` | `42`, `2.5` |
| `nan` | `null` |
| `inf`, `-inf` | `{"number": "inf"}`, `{"number": "-inf"}` |
| `"text"` | `"text"` |
| `#t`, `#f` | `true`, `false` |
| `(1 2 3)`, `'()` | `[1, 2, 3]`, `[]` |
| `(a . 1)` | `{"pair": [{"symbol": "a"}, 1]}` |
| `balance`, `:max-rows` | `{"symbol": "balance"}`, `{"keyword": ":max-rows"}` |
| `#(1 2 3)` | `{"vector": [1, 2, 3]}` |
| `2024-01-02` | `{"date": "2024-01-02"}` |
| a table | `{"table": [["id", ["a", "b"]], ["balance", [100, 90]]]}` |
| a hash table | `{"hash-table": [[key, value], ...]}` |
| a struct | `{"struct": "point", "slots": {"x": 1, "y": 2}}` |
| a regression model | `{"model": {"kind": "linear", "coefficients": [...], ...}}` |

The file has a line per variable:

```
{"format": "morris-lisp variables", "version": 1, "saved": "2026-10-05 14:30:00",
 "variables": {
  "loans": {"table": [["id", ["a", "b"]], ["balance", [100, 90]]]},
  "rates": {"vector": [0.05, 0.06]}
 }}
```

### Metaprogramming

#### `(eval expr)`
Evaluates `expr` — a piece of Lisp code as *data*, e.g. built with
`quasiquote`/`list`/`cons`, or read from a string/file — in the top-level
global environment (not the caller's local/lexical environment). A
macro's own expansion is evaluated automatically already; `eval` is for
the separate case of constructing or obtaining an expression some other
way and wanting to run it directly.

```lisp
(define code (list '+ 1 2 (list '* 3 4)))
(eval code)                    ; => 15
```

#### `(read-from-string text)`
The Lisp expression that `text` is written as, read but not evaluated: the same reader that turns a program's text into lists.
`eval` then runs it. That is what "code is data" means: a program is lists, and a list can be made, looked at, and changed like any
other. An error if the text has no expression, or more than one (to read several, put the text in parentheses, and they are read as
one list). What prints so that it reads back is read as what it is: a struct, `#S(point :x 1 :y 2)` (if its type is defined), a hash
table, `#H(("a" . 1))`, a date, `2026-11-20`, and a function, `#.(lambda (x) (* x 2))` or `#.car` (see "Functions print as their code"). Reading
runs nothing; a function in the text is made, from its code, but not called. Something written `#<...>`, which is not data, is an error.

```lisp
(read-from-string "(+ 1 2)")             ; => (+ 1 2)
(car (read-from-string "(+ 1 2)"))       ; => +
(eval (read-from-string "(+ 1 2)"))      ; => 3
(read-from-string "((1 2 3) (4 5))")     ; => ((1 2 3) (4 5))
```

#### `(write-to-string x [:readably #t])`
`x` as text that `read-from-string` reads back as it was, as Common Lisp's `write-to-string` writes it: a string in quotes (with `\"` for a
quote in it), a symbol without, a date as `2026-11-20`, a struct as `#S(type :slot value ...)`, a hash table as `#H((key . value) ...)`,
and a function as `#.` and its code, or its name (see "Functions print as their code"). `to-string`, `format` and `display` show a string
as its characters, without the quotes, which is for people; this is for text that a program reads again, such as the file that
`save-deal` writes (see the CMO manual). Two things don't come back as they were: a closure, which comes back as its code without the
values of the variables it used, and what is not data, written `#<...>`, which doesn't come back at all. With `:readably #t` either is
an error that says what it is, as Common Lisp's `*print-readably*` makes it, so that what is written is sure to read back. A list, struct
or hash table that holds itself is an error too, with or without it: the writing would never end.

```lisp
(string-length (write-to-string "abc"))                   ; => 5
(write-to-string '(1 "two" three))                        ; => (1 "two" three)
(read-from-string (write-to-string '(1 "two" three)))     ; => (1 "two" three)
(write-to-string (list car (lambda (x) (* x 2))) :readably #t)   ; => (#.car #.(lambda (x) (* x 2)))
(define (constant rate) (lambda (index) rate))
(catch-error (write-to-string (constant 0.06) :readably #t) (message) message)   ; => "write-to-string: the function #.(lambda (index) rate) uses rate, a variable of the place where it was made, and its code doesn't have its value: read back, it would look it up at the top level instead"
```

#### `(closure-variables f)`
The variables that the function `f` uses of the place where it was made, when that was inside a function or a `let`, not the top
level: `'()` unless `f` is a *closure*. `f` prints as its code, which doesn't have the values of these variables, so the function that
its printed form reads back as looks them up at the top level instead (see "Functions print as their code"). `'()` for a builtin, and
for a function that uses only its own parameters and the top-level variables, whose printed form is all of it. It is found by looking at
the names in the code (leaving out what is quoted), so a name that the function makes a variable of its own, in a `let` inside it, is
counted if the place it was made has a variable of that name too.

```lisp
(define (constant rate) (lambda (index) rate))
(closure-variables (constant 0.06))                           ; => (rate)
(closure-variables (let ((n 2)) (lambda (x) (* x x))))        ; => ()
(closure-variables constant)                                  ; => ()
```

#### `(apply f arg1 ... args)`
See "Pairs and lists", above — documented once there, since it's equally a
list operation and a metaprogramming tool.

#### `(gensym ["prefix"])`
Returns a new symbol that can't collide with any other name in the
program. The standard tool for avoiding accidental variable capture when
hand-writing a macro — see "Macros", above, for what goes wrong without it
(the old `while`) and how `while` uses it now. `dolist`, `do`, and `case`
use it for the same reason.

It prints as `%prefix-N`, where `N` counts up (`prefix` defaults to
`"g"`), so different ones are easy to tell apart. But the name is only for
printing. As in Common Lisp, a gensym is an *uninterned* symbol: it's
equal only to itself. An ordinary symbol with the same name, whether you
typed it or made it with `string->symbol`, is a different symbol. So
even code that happens to use the name `%g-1` can't collide with it.

```lisp
(gensym)                        ; => %g-1  (an incrementing counter)
(gensym "tmp")                  ; => %tmp-2
(define g (gensym))
(eq? g g)                                          ; => #t
(eq? g (string->symbol (symbol->string g)))        ; => #f  (same name, different symbol)
```

If you copy a macro expansion from `macroexpand-1` and paste it into your
program, the pasted names are ordinary symbols, but every copy of each
name is the same symbol, so the pasted code still works.

#### `(load "path.lsp")`
See "Input / output", above — documented once there.

#### `(error [:kind kind] message arg...)`
Raises `LispError` with a message built by rendering each argument the way
`display` would and joining them with spaces (so `(error "bad value:" x)`
reads naturally). For signaling a problem from your own Lisp code — e.g. a
library like `column_engine.lsp` reporting a circular dependency. Given
`:kind` and a symbol first, the error is of that kind, which
`(catch-error ... :only (kind) ...)` catches (see "Catching only the
problems you expect", under `catch-error`).

```lisp
(error "bad value:" 42)        ; raises LispError: bad value: 42
```

#### `(catch-error protected-expr (var) [:only kinds] handler-body...)`
See "Errors and cleanup", above — documented once there (it's a special form,
not a function: `protected-expr` must NOT be evaluated eagerly, since the
whole point is to catch what happens when it's evaluated).

#### `(throw tag [value])`, `(catch tag body...)`, `(unwind-protect protected-expr cleanup-expr...)`
See "Errors and cleanup", above. `throw` jumps out to the matching `catch`;
`unwind-protect` makes sure cleanup code runs.

#### `(assert test [message...])`
See "Errors and cleanup", above.

### Help

Every function of the libraries, and most builtins, has a docstring that says how it is called and what it does. These show it, in
a notebook or the console. The documentation of a name comes from the first of these that has it:

1. Its **docstring**: the string a function's body begins with, `(define (f x) "What f does." ...)`; a builtin's own, which begins
   with how it is called; or what `defgeneric` was given. The functions that `defstruct` makes have one too.
2. For a **library function that is not loaded yet** (`lib/autoloads.lsp` makes a stand-in for each, with `lazy-load`), its
   definition in the library's file, which is read and not loaded: its parameters and docstring, or, for a function a `defstruct`
   makes, the `defstruct` and the comment lines under it.
3. The **section of a manual** whose heading shows how it is called: the special forms, the standard macros, and the builtins
   without a docstring of their own. At most 40 lines of it are shown.

In a notebook, **Tab** completes a name from those defined at the top level (not a function's own local variables), and
**Shift-Tab** shows the help of the name at the cursor. The code is in `lisp_help.py`.

#### `(help name)`
Shows the documentation of `name` -- a function, a macro, a special form, or a variable (whose value it shows) -- and returns
nothing. It is a macro, and does not evaluate the name, so `(help dolist)`, `(help 'dolist)` and `(help if)` all work. A name that
is not defined says so, and how to look for it.

```lisp
(define (square x) "The square of x." (* x x))
(help square)             ; shows (square x), and under it The square of x.
(help deal-hedge)         ; from lib/deal_hedge.lsp, which is not loaded to show it
```

#### `(documentation name)`
The text that `help` shows, as a string, or `#f` if there is none. `name` is a symbol, a string, or the function itself.

```lisp
(define (square x) "The square of x." (* x x))
(documentation 'square)            ; the string that (help square) shows
(documentation 'no-such-name)      ; => #f
```

#### `(function-parameters f)`
The parameters of the function `f`, as its definition writes them. For a library function that is not loaded yet, they are read
from its library's file, which is not loaded. A builtin's parameters are not known: that is an error. `define-form` uses it.

```lisp
(define (payment amount &optional (years 30) &key (rate 0.05)) amount)
(function-parameters payment)      ; => (amount &optional (years 30) &key (rate 0.05))
```

#### `(apropos text)`
Shows each name that has `text` in it (a string or a symbol; capital letters are the same as small ones), in alphabetical order,
with the first line of its documentation, which is usually how it is called. The library functions that are not loaded yet are
among them; names that begin with `%` or have `--` in them, which the interpreter and the libraries use inside themselves, are not.
Returns nothing.

```lisp
(apropos "hedge")    ; deal-hedge  (deal-hedge deal name), deal-hedge-pairs ..., and the others
```

### Introspection / debugging

`pretty-print-function` and `pretty-print-macro` are macros (in
`macros_init.lsp`, built with `defmacro` and backquote, the same as
anything you could write yourself) so that you can write the bare name
directly — `(pretty-print-function my-func)` — instead of quoting it.

#### `(pretty-print x)`
Verbose, deliberately unattractive printing of any value: every list
element goes on its own line, and a list's closing parenthesis is printed
alone, on its own line, directly under the COLUMN of its matching opening
parenthesis -- except that a list or vector with no sublists, and no more
than 8 elements, is printed on one line, `(b c)`, since there is nothing in
it to match up (the limit is `PRETTY_PRINT_ONE_LINE_LIMIT` in
`lisp_core.py`). This is not meant for everyday reading — `display`/`print`
already do that — it's meant to make a misplaced or mismatched parenthesis
impossible to miss: scan straight down any closing paren's column and you
can see exactly which opening paren it closes. A procedure or macro value
is shown as its reconstructed, name-free `(lambda ...)`/`(defmacro
<anonymous> ...)` source (see `pretty-print-function`, below, for the
named version); a hash table is spread out as a list is, an entry,
`(key . value)`, to a line; anything else prints as-is.
Writes to the current output with a trailing newline. Returns `'()`.

```lisp
(pretty-print '(a (b c) (d (e f) g)))
```
prints:
```
(a
 (b c)
 (d
  (e f)
  g
 )
)
```

#### `(pretty-print-function name)`
Pretty-prints the reconstructed `(define (name params...) body...)` source
of the user-defined function currently bound to `name` — the tool for
visually hunting down a paren-matching mistake in a function definition.
Because a `Procedure` value stores its already-parsed parameter list and
body, this reconstruction is semantically faithful, but **not** a
byte-exact copy of what you originally typed: the reader discards comments
and doesn't remember your original whitespace/formatting. Raises
`LispError` if `name` isn't a user-defined function.

```lisp
(define (square n) (* n n))
(pretty-print-function square)
```
prints:
```
(define
 (square n)
 (* n n)
)
```

#### `(pretty-print-macro name)`
Same idea as `pretty-print-function`, but for a macro, reconstructing
`(defmacro name (params...) body...)`. Raises `LispError` if `name` isn't
a macro.

```lisp
(defmacro double-it (x) `(* 2 ,x))
(pretty-print-macro double-it)
```

#### `(macroexpand-1 'form)`, `(macroexpand 'form)`
Shows what a macro CALL turns into, without evaluating (or running any side
effect of) either the call or its expansion — the complement to
`pretty-print-macro`, which shows a macro's *definition* rather than one
particular *use* of it. `form` must be quoted (or otherwise already a piece
of Lisp data) yourself — like `eval`, neither function auto-quotes its
argument. `macroexpand-1` expands the outermost form exactly one level;
`macroexpand` keeps re-expanding the outermost form as long as it's still a
macro call (so a macro that itself expands into a call to another macro is
fully unwound in one step). Neither expands macro calls nested *inside* the
result — only the outermost form. Returns `form` unchanged if it isn't a
macro call at all.

```lisp
(defmacro my-unless (test then) `(if (not ,test) ,then '()))
(macroexpand-1 '(my-unless (> 1 2) 'shown))
                                ; => (if (not (> 1 2)) (quote shown) (quote ()))
```

See "why gensym is needed" in the Macros section, above, for a worked
example of using `macroexpand-1` to see exactly which name a
non-hygienic macro leaks into its expansion.

#### `(print-macroexpansion 'form)`
`(macroexpand form)`, pretty-printed (via `pretty-print`) instead of
returned as a value — the quickest way to actually look at a nested
expansion at a glance, rather than parsing a `to_string`-formatted result
back into your own head.

```lisp
(print-macroexpansion '(while (< i 10) (display i)))
```

#### `(defined-functions)`
Returns a list of every name currently bound, at the top level, to a
user-defined function (something made with `lambda`/`define` — not a
built-in), in the order each was first defined. There's no separate
registry to keep in sync — this just filters the live environment each
time it's called, so it's always exactly correct, including brand-new
definitions, automatically.

```lisp
(define (square n) (* n n))
(defined-functions)            ; => (square ...plus anything else you've defined)
```

#### `(defined-macros)`
The same idea, for macros: every macro defined at the top level, in the
order they were defined. The standard macros (`let`, `dolist`, `while`,
`case`, `loop`, and the others in "Special forms and standard macros"; they're written in
Lisp, in `macros_init.lsp` and `loop.lsp`) come first, then any macros
from `init.lsp`, then yours.

```lisp
(defmacro double-it (x) `(* 2 ,x))
(member 'double-it (defined-macros))      ; => (double-it)
(member 'loop (defined-macros))           ; => (loop return double-it)
```

#### `(bound-variables)`
Returns a list of every top-level name bound to a plain *value* rather
than a function, macro, or built-in procedure — i.e. ordinary `define`d
data: numbers, strings, lists, vectors, dates, and so on.

```lisp
(define pi 3.14159)
(bound-variables)              ; => (pi ...plus anything else you've define'd as data)
```

#### `(breakpoint [message])`
A special form: see "Debugging", under "Special forms and standard macros", above. It stops the program right where
it's written; see "Debugging", below, for what a stop does.

### Debugging

A running program can be **stopped**, to look at its variables, change
them, and see how it got there. There are three ways to stop it:

- **`(breakpoint)`**, written in your code, stops right where it is.
- **`(break f)`** stops each time the procedure `f` is called, without
  touching `f`'s code.
- **`(break-on-error #t)`** stops where an error happens, while the calls
  it's about to leave are still there to look at.

**What a stop does.** If no debug hook is registered, the **debug REPL**
opens (at a terminal, a prompt; in a Jupyter notebook, a set of widgets: see
"Where the debug REPL works", below). If one is (see `set-debug-hook!`),
the hook is called instead, and
*it* decides: it can print something, look around with `(locals)`, and then
call `(debug-repl)` to open the debug REPL, call `(abort)` to give up, or
just return, and the program carries on. A hook needs no console, so hooks
work in scripts and in Jupyter.

**The debug REPL** is a prompt, opened in the middle of the program. What
you type is evaluated in the scope where the program stopped: for a
procedure that's stopped by `break`, the scope where its parameters are
bound to the arguments of this call, so you can look at them and change
them with `set!`. These commands are also there:

| Type | What happens |
|---|---|
| `(continue)`, `(exit)`, or Ctrl-D | The program resumes. (At a stop for an error, that lets the error go on its way.) |
| `(abort)` | The whole computation is abandoned, back to the top level. |
| `(locals)` | The variables you can see, with their values. |
| `(backtrace)` | The chain of calls that led here (see "Verbose mode and stack traces"). |
| anything else | Evaluated, and the result printed (cut off after 2,000 characters, so a big vector doesn't flood the console). An error is reported, and you stay at the prompt. |

A session at the console:

```
lisp> (define (monthly-interest balance rate) (* balance (/ rate 12)))
monthly-interest
lisp> (break monthly-interest)
monthly-interest
lisp> (monthly-interest 1000 0.06)
--- break: entering monthly-interest(1000, 0.06) ---
--- monthly-interest: debug REPL -- (continue) resumes, (abort) abandons the computation, (locals) shows the variables ---
monthly-interest> (locals)
((balance . 1000) (rate . 0.06))
monthly-interest> (set! rate 0.12)
()
monthly-interest> (continue)
--- monthly-interest: resuming ---
10.0
```

The rate was changed from 0.06 to 0.12 at the stop, so the result is 10.0,
not 5.0. Calling a `break`-ed procedure from the debug REPL stops again,
one level deeper; `(continue)` returns to the stop above, and `(abort)`
ends them all.

`debugging_example.lsp` is a worked example that uses a hook, so it needs no
console: it logs calls, stops on a condition, and looks at the variables
where an error happened. Run it from `lisp_interp/examples/`:

```bash
python3 ../lisp_interpreter.py debugging_example.lsp
```

#### `(break procedure-or-name [condition])`
Sets a breakpoint: from now on, the program stops each time a procedure
with this name is called, after its parameters are bound to the arguments
and before its body runs. Give the procedure itself or its name, as a
symbol or a string. `(break f)` and `(break 'f)` do the same thing, because
`(break f)` gets the procedure `f` and uses its name. Returns the name.

```lisp
(define (monthly-interest balance rate) (* balance (/ rate 12)))
(break monthly-interest)                    ; => monthly-interest
(break 'monthly-interest)                   ; => monthly-interest  (the same breakpoint)
(breakpoints)                      ; => ((monthly-interest))
```

- **It goes on the name.** Every procedure called `monthly-interest` stops,
  including one you define later, a local one, and a new definition that
  replaces the old one. Every call stops: recursive calls, tail calls, and
  calls made by `map` and other functions that take a procedure. If the name
  isn't a global function yet, `break` says so in a note, and the breakpoint
  is set anyway.
- **A condition.** The optional second argument is an expression, evaluated
  in the procedure's scope, so it can use the parameters by name. The program
  stops only when it's true. It's quoted, because `break` is a function and
  the expression is to be evaluated later, at each call. An error in the
  condition is an error of the program.

```lisp
(define (monthly-interest balance rate) (* balance (/ rate 12)))
(break monthly-interest)
(break monthly-interest '(> balance 5000))  ; => monthly-interest  (only for big loans; this replaces the old breakpoint)
(breakpoints)                      ; => ((monthly-interest (> balance 5000)))
```

- **Not for everything.** Only functions you define can have breakpoints:
  `(break car)` and a macro are errors, and so is a procedure with no name
  (a `lambda` that was never `define`d).
- **The stop** prints `--- break: entering monthly-interest(1000, 0.06) ---` and opens
  the debug REPL, or, if there's a hook, calls it with the kind `break`.

#### `(unbreak [procedure-or-name])`
Removes the breakpoint on a procedure. `(unbreak)` with no argument removes
every breakpoint. Removing one that isn't there does nothing. Returns `'()`.

```lisp
(define (monthly-interest balance rate) (* balance (/ rate 12)))
(break monthly-interest)
(unbreak monthly-interest)
(breakpoints)                      ; => ()
```

#### `(breakpoints)`
The breakpoints that are set, as a list with one entry for each: `(name)`,
or `(name condition)` if it has a condition. It has the same shape as the
`break` call that made it.

```lisp
(define (f x) x)
(define (g x) x)
(break f)
(break g '(> x 5))
(breakpoints)                      ; => ((f) (g (> x 5)))
```

#### `(set-debug-hook! procedure)`, `(debug-hook)`
`(set-debug-hook! procedure)` registers a **debug hook**: a procedure that's
called at every stop, in place of opening the debug REPL. It takes three
arguments:

| Argument | For `break` | For `breakpoint` | For `error` |
|---|---|---|---|
| `kind` | the symbol `break` | `breakpoint` | `error` |
| `name` | the procedure's name | the message given to `(breakpoint message)`, or `'()` | the error message, as a string |
| `args` | the list of the arguments | `'()` | `'()` |

`kind` is a symbol, so compare it with `eq?`: `(eq? kind 'error)`. The
hook's return value is ignored. What it does decides what happens next:

- **Just return** (after printing or counting something, say), and the
  program carries on. A hook that only prints is a way to trace particular
  procedures with your own output.
- **`(debug-repl)`** opens the debug REPL, at this stop.
- **`(abort)`** abandons the computation. **`(throw tag value)`** leaves it
  for a `catch` you wrote, so the program can recover.
- Inside the hook, **`(locals)`** gives the variables where the program
  stopped, and `(backtrace)` shows the calls that led there.

`(set-debug-hook! '())` removes the hook. `set-debug-hook!` returns the hook
that was there before (or `'()`), so you can put it back, and `(debug-hook)`
returns the current one. Something that isn't a procedure is an error.

```lisp
(define (monthly-interest balance rate) (* balance (/ rate 12)))
(define events '())
(define (note kind name args)
  (set! events (cons (list kind name args) events)))
(set-debug-hook! note)
(break monthly-interest)
(monthly-interest 1000 0.06)                ; => 5.0  (the hook returned, so the program went on)
events                                ; => ((break monthly-interest (1000 0.06)))
```

A hook that decides whether to open the debug REPL, here only for a large
loan:

```
(set-debug-hook!
  (lambda (kind name args)
    (display (format "called {} {}\n" name args))
    (if (> (car args) 5000)
        (debug-repl))))
```

Two more things to know. **Calls the hook itself makes never stop**, so a
hook can call a procedure that has a breakpoint without setting off
itself; the debug REPL is different, because you may want to stop there.
And **an error in the hook is an error of the program**, reported like any
other.

A hook that does nothing, `(set-debug-hook! (lambda (kind name args) '()))`,
silences every breakpoint, `(breakpoint)` forms included, without editing
any code.

#### `(debug-repl)`
Opens the debug REPL at the stop the program is at. It's for a debug hook:
when there's no hook, this is what a stop does anyway. Outside a stop it's an
error (to stop in your own code, write `(breakpoint)`). Returns `'()` when
the REPL is left with `(continue)`.

#### `(abort)`
Abandons the whole computation, and goes back to the top level, from the
debug REPL or from a hook (or anywhere else). What "the top level" is
depends on where you're running:

| Where | What `(abort)` does |
|---|---|
| The console REPL | Prints `Aborted -- back at the top level.` and gives you the next prompt. |
| A script | Ends the run, printing `Aborted.` on stderr, with exit status 1. (There's nothing to go back to, and going on with a computation whose result is missing would only produce more errors.) |
| Jupyter | The cell ends with an `Aborted` error. |

`catch-error` doesn't catch an abort, because it isn't an error, and
`unwind-protect` cleanups run on the way out, so a connection that
`with-sqlite` opened is still closed.

#### `(locals)`
The variables visible where the program is stopped, as an association list
of `(name . value)`, innermost scope first: for a procedure, its parameters
and internal definitions, then those of any procedures it's inside. Global
variables are left out, and so are the hidden `%` names the interpreter
makes for itself (for `dolist`, say). If a name is in two scopes, only the
innermost is shown. Use it in the debug REPL or in a hook; anywhere else it's
an error, because the program isn't stopped.

```
monthly-interest> (locals)
((balance . 1000) (rate . 0.06))
```

Values are returned as they are, so a hook that prints `(locals)` can print a
lot when a variable holds a big vector.

#### `(break-on-error [flag])`
`(break-on-error #t)` makes the program stop where an error happens, while
the calls it's about to leave are still in progress, so you can look at the
variables in the failing scope. `(break-on-error #f)` turns it off, and it's
off to begin with. `(break-on-error)` says which it is now. Setting it returns
the previous setting.

The stop has the kind `error`, and prints `--- error: car: not a pair: 5 ---`
before the debug REPL opens (or calls the hook, with the message as `name`).
The REPL says `(continue)` "lets the error go on": the error can't be undone,
so continuing is the same as if there had been no stop, and it's reported
in the usual way. `(abort)` leaves without the report.

Not every error stops. **An error that a `catch-error` will handle doesn't**,
because the program expects it, and neither does running out of stack. An
error typed at the debug REPL is just reported, without stopping again.

With a hook that prints, this gives an error report that includes the
variables at the failure, in any front end. This hook shows them and then
recovers with `throw`, as `debugging_example.lsp` does:

```
(set-debug-hook!
  (lambda (kind name args)
    (if (eq? kind 'error)
        (begin
          (display (format "stopped by an error: {}\n" name))
          (display (format "variables there: {}\n" (locals)))
          (throw 'gave-up 'no-payment)))))
(break-on-error #t)
(catch 'gave-up (level-payment 100000 0 360))
```

prints

```
stopped by an error: /: division by zero
variables there: ((r . 0.0) (balance . 100000) (annual-percent . 0) (months . 360))
```

and the `catch` returns `no-payment`.

**Where the debug REPL works.** At a **terminal** (running a script, or
interactively) it reads the real console with `input()`, as described above.
In a **Jupyter notebook**, JupyterLab or Notebook, it's made of widgets, in the
output of the cell that's running (see below).

**The debug REPL in Jupyter.** When the program stops in a notebook cell, the
cell shows:

- the stop, `--- break: entering monthly-interest(1000, 0.06) ---`, and a heading such
  as `monthly-interest> debug REPL`;
- a **text area** with a **Run** button. Type Lisp and press Run, and it's
  evaluated in the scope where the program stopped, as at the console (any
  number of forms; an error stops the rest). The text stays in the box, so you can
  change it and run it again. The pair is made with ipywidgets'
  `interact_manual`, which runs its function when the button is pressed;
- **Continue** and **Abort** buttons (the same as typing `(continue)` or
  `(abort)`), and **Locals** and **Backtrace** buttons, for the two commonest
  commands;
- a **transcript** of what you typed and what came back, including what your
  Lisp `display`ed, and long results cut off as at the console.

The cell is still running the whole time (its `[*]` and the kernel's "Busy"
stay up), and the widgets work: that's the point. When you press Continue
or Abort, or leave with `(continue)` or `(abort)`, the controls switch
off, the transcript stays, and the cell carries on or ends with an
`Aborted` error. Some things to know:

- **Other cells wait their turn.** Cells you've already sent to the kernel,
  such as the ones below in "Run All", stay queued, in order, until the
  stopped cell is finished, exactly as they would if it were merely slow.
- **A stop inside a stop works.** Type a call to a procedure with a breakpoint
  and it stops again, with a second set of widgets (in the output of the Run that
  caused it). Continue that one to return to the first, and so on.
- **Interrupt Kernel and Restart Kernel** abort the computation, and close the
  REPL, instead of leaving the kernel waiting.
- It needs **ipywidgets**, which Jupyter installs. Without it, the
  debug REPL says so, and the program carries on. A debug hook
  that prints needs no widgets at all.
- It works with **ipykernel 6 and 7** (`python3 -m pip show ipykernel`, in a terminal, says which a
  computer has). With another version it may say that it can't open, and the program carries on.
- This is the `morris_lisp` kernel (`lisp_kernel.py`). Running
  `python3 lisp_interpreter.py` in a terminal, in a notebook or not,
  still has the console REPL.

`lisp_jupyter_debug.py` has the details of how a widget click reaches the
kernel while a cell is still running, which a kernel normally doesn't allow.

**Good to know.** Breakpoints, the hook, and `break-on-error` belong to the
whole interpreter, like `verbose`, not to one environment. They cost
nothing when there are no breakpoints. A breakpoint stops *procedures*
being called; to look at what a procedure does inside, put `(breakpoint)`
there, or use `(verbose 2)` to see every call and return.

### Verbose mode and stack traces

Two aids for finding out *what your program is doing* and *how it got
into trouble*, both built on the same thing: every call of a user-defined
procedure (or macro transformer) leaves a frame on the evaluator's control
stack recording **which procedure was called, with which arguments**.

**Names.** A procedure's name is whatever it was `define`d as:
`(define (f x) ...)` is named `f`; `(define g (lambda ...))` names that
lambda `g`, if it doesn't already have a name (so `(define h g)` doesn't
rename it); a `defstruct`'s `make-<name>` constructors are named. A
procedure never bound to a name is `<lambda>`. In a trace and in an error
message a procedure is shown by its name, `#<procedure square>`, or
`#<procedure>` when it has none; printed, as a cell's value or by `print`,
it is its code (see "Functions print as their code").

#### `(verbose [level])`
Turns call tracing on and off. With no argument, returns the current level.
With one, sets it and returns the **previous** level, so you can restore it.
`#t` and `#f` mean levels 1 and 0.

| Level | Logged |
|---|---|
| `0` | nothing (the default) |
| `1` | each call of a user-defined procedure, **by name** |
| `2` | each call **with its arguments**, and each return **with its value** |
| `3` | everything in 2, plus every **macro expansion** |

```lisp
(define (fact n) (if (= n 0) 1 (* n (fact (- n 1)))))
(verbose 2)
(fact 3)
(verbose 0)
```

```text
> (fact 3)
  > (fact 2)
    > (fact 1)
      > (fact 0)
      < (fact 0) => 1
    < (fact 1) => 1
  < (fact 2) => 2
< (fact 3) => 6
```

`>` is a call, `<` its return, indented by call depth. A call in **tail
position** is written `>>` instead: it *replaces* its caller's frame (which
is what makes tail calls constant-space), so it sits at the caller's depth,
and the eventual return line says how many calls it absorbed:

```text
> (count-down 3)
>> (count-down 2)
>> (count-down 1)
>> (count-down 0)
< (count-down 0) => done  [after 3 tail calls]
```

At level 3, a macro call also logs the form and what it expanded to, when
the macro expands it (the first time the call is evaluated; see "Macros"):
`~ (unless #f (quote ran)) => (if #f (quote ()) (begin (quote ran)))`.
Since `let`, `let*`, and `dolist` are macros, their expansions show up too.

- Only **user-defined procedures** are traced — not built-ins like `+` or
  `car`, and not `let`/`let*`/`dolist` scopes (which are variable scopes,
  not calls; `dolist`'s hidden loop procedure does show up, as
  `%dolist-loop-N`). A callback run by a built-in (`map`, `filter`, ...) is
  traced like any other call. Calls a macro makes while it builds its
  expansion aren't traced: they're the macro's work, not your program's.
- Values are **summarized**, never printed in full — a long list shows its
  first few elements and `...`, a big vector shows `#(7 7 7 ... n=1000000)` —
  so tracing a call on a large dataset stays fast and readable.
- Trace lines go **wherever `display` output goes**: the console, a Jupyter cell, or a file after `redirect-output`. Interleaved with
  your own output, in order.
- Level 0 costs nothing measurable, and turning tracing on mid-run is safe
  (indentation is counted from where you turned it on).
- Start a whole run traced with `-v`/`-vv`/`-vvv`/`--verbose=N` on the
  command line, or the `LISP_VERBOSE` environment variable.

```lisp
(define old (verbose 1))       ; tracing on; old is the previous level (0)
; ... run the suspicious code ...
(verbose old)                  ; restore whatever it was
```

#### Stack traces
When an error escapes, it is reported together with the chain of procedure
calls that led to it — oldest first, so the most recent call is right above
the message, like Python's:

```text
Lisp traceback (most recent call last):
  (outer 5)
  (middle 5)  [+1 tail call]
  (inner 5)
Error: car: not a pair: 5
```

This appears wherever errors are shown — batch mode (which then exits with
status 1), the console REPL, and Jupyter's error box — and it
is always on, whether or not `verbose` is. Each line is `(name arguments...)`
(summarized, as above), plus a note when there is something to explain:

- `[+N tail calls]` — that call replaced N earlier callers by tail-calling
  its way out (as in any tail-call-optimizing Lisp, a caller that tail-called
  is no longer on the stack, so it can't be listed; the count accounts for
  them). In the example, `helper` tail-called `middle`.
- `[arguments rejected]` — the call never started because its arguments
  were wrong (too few/many, an unknown `:keyword`): the trace names the
  procedure that was called incorrectly, e.g. `(make-point :z 1)`.
- `[macro transformer]` — the error happened while a macro was computing
  its expansion, rather than in the code it expanded to.

A very deep stack (say, runaway recursion) shows its outermost 10 and
innermost 30 calls with `... N more calls ...` between. An error raised
outside any procedure call has no chain, just the `Error:` line. A call
that is caught with `catch-error` leaves nothing behind.

#### `(backtrace)`
Prints the same chain for the **current** point in the program, without an
error — a special form, so it takes no arguments and can be dropped anywhere.
It sees through callbacks (`map`, `filter`, ...) and macro transformers, and
typed at a `(breakpoint)`'s debug prompt it shows the paused program's chain.
Returns `'()`.

```lisp
(define (c) (backtrace) 0)
(define (b) (list (c)))
(define (a) (list (b)))
(a)
```

```text
Lisp call stack (most recent call last):
  (a)
  (b)
  (c)
```

### Profiling

#### `(time expression)`
Evaluates `expression`, shows how long it took, and returns its value -- as
`%time` does in a Python notebook. For which of a program's functions take
the time, profile them (below).

```lisp
(time (vector-sum (vector-range 0 1000000)))   ; shows  time: 0.004 seconds
```

To find out where a program spends its time, say which functions to watch, run
the program, and ask what was found:

```lisp
(load "sql.lsp")                          ; the SQL interpreter, for something to watch
(profile 'peg--match-item 'peg--call-rule 'tokenize 'string-downcase)
(sql "SELECT 1 + 2")
(show-profile)                            ; a table, the function that took the most time first
(unprofile)                               ; stop watching them all
```

#### `(profile function-or-name ... [:time #f])`
From now on, counts the calls of each function and times them. A function is
given as its name (`'fib`) or as the procedure itself; either way it is found by
its name, as `break` does, so it covers a local function or a function defined
again later, and the name of a function not defined yet is remembered. The
built-in functions can be profiled too (`'table-group-by`, `'map`). A macro can't
be: it is expanded once, not each time it is used. Returns the names.

For each function two times are kept. The **total** time is the time in all of its
calls, including what they call; a call of the function inside a call of the same
function isn't counted again, so a recursive function's total is the time of the
outermost calls. The **self** time is the total less the time in calls of *other
functions being profiled*: it is what the function itself used, if all the functions
that matter are watched, and if some aren't, their time is in the self time of the
function that called them.

`:time #f` only counts, which costs less. A program that isn't being profiled pays
almost nothing for the feature, and a function that calls itself in tail position is
still a loop that uses no more stack when it is profiled. (A pair of functions that
call each other in tail position, both profiled, use a little stack for each call,
which is given back when the loop ends.) A call that ends in an error is counted, but
its time isn't.

#### `(profile-results [:sort key])`, `(show-profile [:sort key])`
What was found, as a table with a row for each function: `function`, `calls`,
`total_s` and `self_s` (seconds), and `ms_per_call` (the self time of a call, in
milliseconds). The times are missing for a function that is only counted. The rows are
in order of self time, or by `:sort` `total`, `calls`, or `name`. `show-profile`
prints the table; `profile-results` returns it, to use as any table.

```lisp
(define (fib n) (if (< n 2) n (+ (fib (- n 1)) (fib (- n 2)))))
(profile 'fib)
(fib 15)                                                      ; => 610
(table-column (profile-results) "calls")                      ; => #(1973)
```

#### `(unprofile function-or-name ...)`, `(profile-reset!)`
`unprofile` stops watching the functions given, or all of them if none is. `profile-reset!`
sets every count and time to zero and goes on watching.

### Test coverage

To find out which functions of a library its tests never call, turn coverage on, load the library,
run its tests, and ask for the report:

```lisp
(coverage-on)
(load "lib_cov.lsp")                      ; every function it defines is noted
; ... run the tests of the library here ...
(coverage-report)                         ; the functions that were never called, by file
```

```text
4 of 6 functions were called (67%).

lib_cov.lsp: 2 of 6 never called
  never-called
  area (shape)
```

(That is what it says of a small library of six functions, after tests that call four of them.)

Coverage is by **function**: a function that is called once counts as covered, whatever it does with
what it is given, and a branch inside it that no test reaches is not seen. It costs a program that
isn't being covered nothing more than the profiler does, which is one test for each call, and
the same test serves both: coverage and `profile` can be on together.

#### `(coverage-on)`, `(coverage-off)`, `(coverage-reset!)`
`coverage-on` starts from nothing, and notes every function that is **defined** from then on, at the
top level, by `define` or `defmethod`, whether in a file or typed in, and counts its **calls**. A
function defined before it was turned on is not noted. A function made inside another, and an
anonymous `lambda`, are left out (they are made again each time, and are not things to test one
by one). A function defined again counts as one, the latest. A method is `name (type)`.
`coverage-off` stops noting, and keeps what was found; `coverage-reset!` forgets what was found and
goes on as it was, on or off.

#### `(coverage-report)`, `(coverage-results [:uncalled #t])`
`coverage-report` prints how many of the functions were called, and the names of those that were not,
under the file they are defined in (`(typed in)` for one that was not in a file).
`coverage-results` is the same as a table, with a row for each function, in the order that they were
defined: `function`, `file`, and `calls`; `:uncalled #t` is only the rows with none.

```lisp
(coverage-on)
(define (double x) (* 2 x))
(define (triple x) (* 3 x))
(double 4)                                                    ; => 8
(table-column (coverage-results) "function")                  ; => #("double" "triple")
(table-column (coverage-results :uncalled #t) "function")     ; => #("triple")
(coverage-off)
```

---

## A short example

```lisp
(define prices (vector 10 20 30 40 50))
(define demand (vector 0 0 1 0 1))          ; y in [0,1]

(define m (logistic-regression prices demand))
(display (model-report m))

(plot-chart (list (list "Demand" prices demand :symbol #t :fit "logistic")))
(save-chart "demand.png")
```

For programs to read — a chess player, a SQL interpreter, a KenKen solver, ELIZA, a Prolog,
and the examples for each part of the library — see
[lisp_example_programs.md](lisp_example_programs.md), which explains the programming
techniques they show.

## How the code is organized

The interpreter is split into these Python files, all in `lisp_interp/`,
along with the standard macros (`macros_init.lsp`, `loop.lsp`) and your
`init.lsp`. Three directories hold the rest:

| Directory | What's in it |
|---|---|
| `lib/` | Lisp libraries you can `load`: `solver.lsp` (Ridders and Nelder-Mead), `vol_smile.lsp` (fitting implied volatility smiles), `option_check.lsp` (option prices checked against simulated paths), `option_methods.lsp` (a stock's options valued three ways), `template.lsp`, `column_engine.lsp`, `model_utils.lsp`, `parser.lsp` (a framework for parsers of small languages: see ["A parser framework"](lisp_library_reference.md#a-parser-framework) in the library manual), `company_screens.lsp` and `covered_calls.lsp` (see ["Choosing companies, and checking the choice"](lisp_library_reference.md#choosing-companies-and-checking-the-choice) and ["Covered calls"](lisp_library_reference.md#covered-calls)), `holdings_risk.lsp`, `factor_model.lsp` and `backtest.lsp` (see ["The risk of your holdings"](lisp_library_reference.md#the-risk-of-your-holdings), ["Factor exposures"](lisp_library_reference.md#factor-exposures) and ["Backtests"](lisp_library_reference.md#backtests)) |
| `examples/` | Example programs (`*_example.lsp`, `prepayment_demo.lsp`), with the data files they read -- among them the five after Norvig's *Paradigms of AI Programming*, a chess program, `chess.lsp`, with its opening book, `chess_book.lsp`, a KenKen solver, and an SQL interpreter, `sql.lsp`. They are described, and the techniques they show explained, in [lisp_example_programs.md](lisp_example_programs.md). Run one from that directory: `python3 ../lisp_interpreter.py macros_example.lsp` |
| `notebooks/` | Jupyter notebooks that use the interpreter (on the `morris_lisp` kernel) |
| `tools/` | `make_contents.py`, which rebuilds the Contents of each document from its headings (run it after adding a section); `build_pool_dataset.py`, which turns Freddie Mac loan-level files into a pool-level CSV; `make_chess_book.py`, which makes the chess program's opening book from PGN files of games; and `mbs_prepayment_data_guide.md`, which explains where that data comes from |

`load` finds files in `lib/` and `examples/` from anywhere (see "Where
`load` finds a file", under "Running it").

The Python files:

| File | What's in it |
|---|---|
| `lisp_interpreter.py` | The command line: what runs when you type `python3 lisp_interpreter.py ...` |
| `lisp_runner.py` | Running Lisp from Python: `new_environment`, `run_file`, `run_text`, and `repl` (the console) -- what the command line and the Jupyter kernel use, and what another Python program can import |
| `lisp_core.py` | The language itself: data types, the reader, environments, the evaluator and special forms, call tracing, and the printer. It imports none of the other files. |
| `lisp_builtins.py` | The general built-in procedures (numbers, lists, strings, making and reading vectors, dates, hash tables, output, ...) and `make_global_env()`, which builds a new environment containing every builtin |
| `lisp_vector_math.py` | Arithmetic, comparisons, statistics, and time-series functions on whole vectors (`vector-mul`, `vector>`, `vector-mean`, `vector-lag`, ...) |
| `lisp_matrix.py` | Matrices: `matrix-multiply`, `matrix-solve`, `matrix-inverse`, ... |
| `lisp_regex.py` | Regular expressions: `regex-search`, `regex-replace`, ... |
| `lisp_tables.py` | Tables: `table-filter`, `table-sort`, `table-group-by`, `table-join`, ... |
| `lisp_stratify.py` | Stratification tables: `stratify`, `stratify-all`, `stratify-plan` |
| `lisp_explore.py` | A first look at a table: `table-profile`, `table-missing`, `table-outliers`, `table-correlations` |
| `lisp_cluster.py` | `table-cluster`: groups of alike rows (k-means), as a new column |
| `lisp_time_series.py` | Month numbers and monthly series: `yyyymm->month-number`, `series-monthly`, `series-table`, ... |
| `lisp_help.py` | `help`'s documentation, `documentation`, `apropos`, and the notebook's Tab and Shift-Tab: where the documentation of a name comes from |
| `lisp_profile.py` | `profile`, `unprofile`, `profile-reset!`, `profile-results`, `show-profile`: the profiling functions (the machinery is in `lisp_core.py`) |
| `lisp_generators.py` | `generator-next`, `generator-done?`, `generator->list`, `generator-close!`: the functions for generators (their macros are in `macros_init.lsp`, and the machinery is in `lisp_core.py`) |
| `lisp_debug.py` | `break`, `unbreak`, `set-debug-hook!`, `abort`, `locals`, `break-on-error`, ...: the debugging functions (the machinery is in `lisp_core.py`) |
| `lisp_regression.py` | `linear-regression`, `lad-regression`, `quantile-regression`, `logistic-regression`, `poisson-regression`, `ridge-regression`, `lasso-regression`, `nonlinear-regression`, `spline-regression`, `spline-lad`, `spline-quantile`, `spline-logistic`, `spline-poisson`, `model-report`, ... (the [regression manual](lisp_regression_manual.md)) |
| `lisp_save.py` | `save-variables` (with its macro in `macros_init.lsp`) and `load-variables`: variables in a JSON file |
| `lisp_simplex.py` | `lp-read-file`, `lp-solve`: linear programming (uses `simplex/`) |
| `lisp_clock.py` | The clock: `current-time`, `today`, `time-add`, `sleep`, `sleep-until`, ... |
| `lisp_options.py` | `bsm-price`, `implied-vol`, the Greeks (`bsm-delta`, ...), `bsm-probability-in-the-money`, `black-price`, `american-price`, `binomial-tree`, `binomial-probability-in-the-money`, ...: option prices |
| `lisp_finance.py` | Day counts (`day-count`, `year-fraction`) and cash-flow math: `npv`, `irr`, `xnpv`, `xirr`, `payment`, `present-value`, `bond-yield`, `duration`, `convexity`, ... |
| `lisp_charts.py` | The `plot-` builtins and `save-chart` (the charts themselves are in `lisp_plot_chart.py` and `lisp_maps.py`) |
| `lisp_plot_chart.py` | `plot-chart`, `plot-histogram`, `plot-panels`: charts of several series, with bars, areas, a secondary axis, reference lines, and panels |
| `lisp_maps.py` | `census-shapes`, `plot-map`: the Census's boundaries of states, counties, tracts, ZIP code areas, ..., and maps of them with an equal-area projection |
| `lisp_csv.py` | `load-csv`, `write-columns-csv` |
| `lisp_sqlite.py` | `sqlite-open`, `sqlite-query`, `sqlite-write-table`, ... |
| `lisp_cloud_database.py` | `cloud-database`, `use-cloud-database`: the database of market history on Cloudflare, read through `sqlite-open` |
| `lisp_http.py` | `http-get-json`, `http-get-csv`, ... (downloads from any web API) |
| `lisp_json.py` | `parse-json`, `json-text`, `read-json-file`, `write-json-file`: JSON read as Lisp data and written from it |
| `lisp_factors.py` | `fama-french-factors`: the Fama-French factors, from Kenneth French's data library |
| `lisp_fred.py` | `fred-table` (downloads from FRED, through `lisp_http.py`) |
| `lisp_nyfed.py` | `nyfed-rates`, `nyfed-rate-details`: the New York Fed's SOFR, EFFR, and other reference rates |
| `lisp_data_common.py` | What the data modules share: reading the credentials file, the years and lists of names they take, and making their tables |
| `lisp_sec.py` | `sec-income-statement`, `sec-balance-sheet`, `sec-financials`, ...: financial statements from the SEC's XBRL data |
| `lisp_fdic.py` | `fdic-balance-sheet`, `fdic-ratios`, `fdic-financials`, `fdic-get`, ...: banks' Call Report data from the FDIC |
| `lisp_bank_screen.py` | `small-bank-screen`, `mutual-banks`: small banks whose stock trades, beside their Call Reports' measures and their price to tangible book; banks owned by their depositors |
| `lisp_company_screen.py` | `company-screen`, `rank-in-groups`: every company whose stock trades, with its price (Schwab), what it earns and owes (the SEC), its value and quality ranks in its industry, and what analysts estimate and how many follow it (Financial Modeling Prep, from the database) |
| `lisp_company_screen_fmp.py` | what Financial Modeling Prep says of each stock (analysts, price targets, earnings reports, debt, sector and industry), read from the database for `company-screen` |
| `lisp_company_screen_prices.py` | how each stock's price has moved (momentum, volatility), from the database's weekly prices, for `company-screen` |
| `lisp_delisted_stocks.py` | the stocks that no longer trade, their prices, industries, and how each ended, for screens of days in the past: a job on Cloudflare runs it each month |
| `lisp_company_screen_history.py` | `company-screen-as-of`: the screen as it would have been on a day in the past, from what was known then |
| `lisp_company_brief.py` | `company-brief`, `company-red-flags`, `company-events`: a brief on a company you don't know (what it does, its numbers, analysts, insiders), its red flags, and what has happened around it, from Financial Modeling Prep, the SEC and other regulators' lists, and news feeds |
| `lisp_company_brief_bank.py` | what `company-brief` says of a bank, from its Call Reports: its figures, its price to tangible book value, and its warning signs |
| `lisp_company_events.py` | the regulators' actions, press release headlines, 8-K items and news of `company-brief` |
| `lisp_fdic_facts.py` | `fdic-company-facts`: a bank's Call Reports laid out as the SEC's facts, so that `three-statement-model` and `compare-companies` work from the FDIC (`:source`) |
| `lisp_baby_bond_terms.py` | `baby-bond-terms`: a baby bond's calls, maturity, and interest days, read from the words of its prospectus at the SEC |
| `lisp_census.py` | `census-get`, `census-profile`, `census-variables`, ...: demographic and economic data from the Census Bureau |
| `lisp_bls.py` | `bls-series`, `bls-local-area`, `bls-names`, ...: prices, jobs, and pay from the Bureau of Labor Statistics |
| `lisp_bea.py` | `bea-series`, `bea-nipa`, `bea-regional`, `bea-get`, ...: the national and regional accounts from the Bureau of Economic Analysis |
| `lisp_tastytrade.py` | `tastytrade-get`, `tastytrade-quotes`, `tastytrade-option-chain`, ... (data from tastytrade; read only) |
| `lisp_alpha_vantage.py` | `alpha-vantage-dividends`, `alpha-vantage-price`, `alpha-vantage-estimates`: a stock's dividends, its latest price, and analysts' estimates, from Alpha Vantage, through `lisp_http.py` |
| `lisp_fmp.py` | `fmp-dividends`, `dividend-history`, `fmp-prices`, `fmp-earnings`, `fmp-price-target`, `fmp-profile`: a stock's dividends, prices, earnings reports, price targets and profile, from Financial Modeling Prep, through `lisp_http.py`; and the total debt `compare-companies` uses |
| `lisp_finra.py` | `finra-tba-prices`, `finra-mbs-prices`, `finra-arm-prices`, `finra-get`, `finra-datasets`: agency MBS prices reported to FINRA's TRACE, and FINRA's other datasets; `finra-corporate-market`: the corporate bond market each day; `finra-short-interest`: the shares of a stock sold short |
| `lisp_sec_insiders.py` | `sec-insider-trades`: what a company's officers, directors, and large owners bought and sold (Form 4) |
| `lisp_insider_purchases.py` | `insiders-database`: what every company's officers, directors, and large owners have bought in the market, kept on Cloudflare by a daily job there, which runs this file: from the SEC's quarterly files and the Form 4s since |
| `lisp_insider_screen.py` | `insider-screen`, `insider-screen-backtest`: the companies whose insiders are buying, and whether that has foretold anything |
| `lisp_special_situations.py` | `special-situations`: tender offers, buyouts, spin-offs, bank conversions, liquidations, and activists, read from the filings at the SEC |
| `lisp_google.py` | `google-login`, `google-sheet`: tables sent to a new Google spreadsheet |
| `lisp_financial_model.py` | `three-statement-model`: a company's three statements from the SEC, forecast by formulas, in a new Google spreadsheet |
| `lisp_financial_bank.py` | The bank model of `three-statement-model`: loans, deposits, interest rates, credit losses |
| `lisp_financial_insurer.py` | The property and casualty insurer model of `three-statement-model`: premiums, loss and expense ratios, float |
| `lisp_financial_asset_manager.py` | The asset manager model of `three-statement-model`: revenue from assets under management and a fee rate |
| `lisp_financial_reit.py` | The REIT model of `three-statement-model`: funds from operations, dividends from them, buying property with debt and new shares |
| `lisp_financial_lender.py` | The consumer lender model of `three-statement-model`: a bank's model for a lender funded by borrowing, with a lender's yields and losses |
| `lisp_financial_dcf.py` | The DCF tab of `three-statement-model`: free cash flow, WACC, terminal value, value per share, returns on invested capital, the growth the price implies, and a sensitivity table |
| `lisp_financial_quality.py` | The Quality and Risk tab of `three-statement-model`: leverage, interest coverage, quality of earnings, the Altman Z'' score, the Piotroski F-score |
| `lisp_financial_equity_valuation.py` | The Valuation tab of a bank's or insurer's `three-statement-model`: excess returns on tangible equity, price to tangible book |
| `lisp_financial_credit.py` | A bank model's Credit Losses and FDIC Call Reports tabs: loans by type, scenarios, funding, securities, commercial real estate |
| `lisp_financial_compare.py` | `compare-companies`: companies' latest statements side by side in a Google sheet, as amounts or percentages of revenue or assets, with live bids and asks and valuation rows, and peers chosen by industry and size |
| `lisp_financial_compare_valuation.py` | The valuation rows at the bottom of a `compare-companies` sheet: market value, enterprise value, multiples, yields, and what a company would be worth at its peers' median multiples |
| `lisp_financial_peers.py` | `comparable-companies`: the stocks in a stock's industry, nearest in market capitalization (from `ticker_industry` and `stock_returns` in the database of market history); and the peers `compare-companies` chooses |
| `lisp_sec_segments.py` | A company's revenue by segment, read from the tagged numbers of its 10-Ks and 10-Qs (for `three-statement-model`) |
| `lisp_schwab.py` | `schwab-login`, `schwab-accounts`, `schwab-positions`, `schwab-quotes`, `schwab-price-history`, `schwab-option-chain`, `schwab-orders`, `schwab-spread-order`, `schwab-multi-leg-order`, ...: your Schwab accounts |
| `lisp_schwab_worker.py` | The Schwab sign-in that the Worker on Cloudflare keeps: asking it for a token, and giving it a sign-in made here |
| `lisp_investment_paths.py` | `daily-returns`, `adjust-returns`, `dividend-schedule`, `bootstrap-path`, `bootstrap-days`, `volatility-model`, `volatility-history`, `volatility-forecast`, `option-value`, `option-payoffs`: simulated prices of an investment, with its volatility starting at today's if asked, and what options on it are worth |
| `lisp_calendar.py` | `trading-day?`, `add-trading-days`, `trading-days-between`, `market-open?`, `nyse-holidays`, ...: the NYSE's trading days |
| `lisp_futures.py` | `futures-curve-fit`, `futures-leg-carry`: a futures curve's rich and cheap contracts, and its carry |
| `lisp_portfolio.py` | `combine-returns`, `bootstrap-paths`, `portfolio-value`, `covariance-matrix`, `correlation-matrix`, `minimum-variance-weights`, `mean-variance-weights`, ...: portfolios |
| `lisp_rates.py` | `simulate-rate-paths`, `calibrate-rate-model`, ...: paths of interest rates, and their fit to option prices; `sofr-*`: SOFR curves (uses `term_structure/`) |
| `lisp_kernel.py`, `lisp_jupyter.py` | The Jupyter kernel |
| `lisp_notebook_files.py` | `file-to-notebook`, `set-slide-types`, `notebook-to-slides`: notebooks as files, and slideshows of them |
| `lisp_jupyter_debug.py` | The debug REPL in Jupyter, made with ipywidgets |
| `tests/` | The tests, a file for each part (see "Running the tests") |
| `run_tests.py` | Runs the tests, all at the same time: `python3 run_tests.py` |

Some Lisp files are loaded into every new environment at startup:
`macros_init.lsp` and `loop.lsp`, the standard macros (see "Standard
macros"), by `make_global_env()`, and then `init.lsp`, your own
definitions, by `load_init_file()`. Both are in `lisp_builtins.py`.

Each file that adds builtins ends with a `BUILTINS` table — a Python dict
from the Lisp name to the Python function that implements it — and
`make_global_env()` in `lisp_builtins.py` copies each of those tables into
every new environment.

## Running the tests

The tests are in `lisp_interp/tests/`, a file for each part of the
interpreter, about 4,000 of them. The main ones:

| File | What it tests |
|---|---|
| `test_language.py` | the reader, special forms, tail calls, macros, structs, errors, the standard macros and `loop`, and loading files |
| `test_builtins.py` | numbers, lists, strings, regular expressions, `format`, hash tables, vectors and vector math, dates, the clock, trading days, and monthly time series |
| `test_tables.py` | tables, displaying them, stratification, CSV files, SQLite, and saving variables |
| `test_charts.py` | charts and maps |
| `test_data_sources.py` | the data sources, each against a stand-in for its web API |
| `test_models.py` | regression, linear programming, the solver, day counts and cash flows, and the template and column-engine libraries |
| `test_investments.py` | option prices, futures curves, the volatility smile, simulated prices, option chains checked against them, and portfolios |
| `test_debugging.py` | tracing, stack traces, breakpoints, and the debug REPL, in the console and in Jupyter |
| `test_generators.py` | generators: a `yield` in every kind of form, the loops that use one, several at once, errors, and leaving one part way |
| `test_profiling.py` | `profile` and its results: counts, times, self time, recursion, tail calls, and built-in functions |
| `test_parser.py` | the parser framework, `lib/parser.lsp`: tokens, each kind of item, errors, and two grammars compared with Python's own parsing |
| `test_programs.py` | the command line, the console (its display, and Control-C), the chess, KenKen, and SQL programs, and the example scripts |
| `test_reference_doc.py` | **the documents**: every ` ```lisp ` example is run, and the test fails if a `; =>` result is no longer what the interpreter returns, or if a form is an error that the document doesn't say is one. So when you change how something behaves, the tests say which documented examples need updating |

`support.py` has what they all use: the interpreter's modules, and
`LispTestCase`, which gives each test a fresh global environment.

They need nothing beyond what the interpreter itself needs (numpy). They
never use the network, your credentials, or any file outside a temporary
directory, so they're safe to run at any time. Run them after changing the
interpreter, a builtin, a `.lsp` library, or a manual.

**Running them.** From the `lisp_interp` directory:

```bash
python3 run_tests.py
```

It runs them **at the same time**, each file in a process of its own, on three quarters of the
computer's cores: about four minutes in all, where one after another they take more than half an
hour. The few slow files are divided, into their classes or their tests, and started first, so
that the end isn't spent waiting for one of them (`SLOW_FILES` and `SLOW_CLASSES`, at the top of
`run_tests.py`: put a file there if it takes more than a minute). It prints a line as each part
ends, the whole report of any that failed, and at the end how many tests ran and which failed.
Other ways to run them:

| Command (in `lisp_interp/`) | What it runs |
|---|---|
| `python3 run_tests.py` | every test, at the same time |
| `python3 run_tests.py test_builtins test_tables` | the tests of some files, at the same time |
| `python3 run_tests.py --workers 4` | every test, four parts at a time |
| `python3 tests/test_builtins.py` | one file's tests, printing a dot for each that passes |
| `python3 tests/test_builtins.py TestFormat` | one group of tests (a test class) |
| `python3 tests/test_builtins.py TestFormat.test_decimals_and_commas` | one test |
| `python3 -m pytest -q tests -k format` | the tests whose names have "format" in them, one after another, using pytest, if it's installed |

To see the names of the groups, run `grep -n "^class Test" tests/*.py`.
Each group's docstring says what it covers.

**The slow examples.** A few example scripts take a while
(`dolist_vectors_map_example.lsp`, about 15 seconds, and the Othello, chess
and KenKen programs), so they're skipped unless you set the
`LISP_TEST_SLOW` environment variable:

```bash
LISP_TEST_SLOW=1 python3 run_tests.py
```

**What isn't tested.** Nothing uses the network or an account: the data
sources (FRED, tastytrade, Schwab, FINRA, and the others) are tested
against a stand-in that answers as the real service does. The
`http-get-*` functions are tested against a small web server that the
tests start on your own computer. The Jupyter kernel is tested by starting a real
one, which takes a few seconds: its error boxes, and the debug REPL, which a
scripted stand-in for the browser types into and clicks. Those tests are
skipped if ipykernel or ipywidgets isn't installed.

**How much of the interpreter the tests run.** `tools/measure_coverage.py`
runs the tests (all of them, or the files named) and reports, for each
`lisp_*.py` file, the share of its lines that ran, and for each `lib/*.lsp`
library, the share of its functions that were called, with the functions
that never were:

```bash
python3 tools/measure_coverage.py
python3 tools/measure_coverage.py tests/test_models.py
```

A Lisp function counts as covered if it was called once, whatever branches
inside it ran. Code the tests run in a separate program, such as
`lisp_interpreter.py`'s command line, shows as never run.

**Reading a failure.** Each failure names the test and shows what was
expected and what happened. For a test that ran Lisp code, it also shows
that code (`source: ...`). A failing example from a manual is listed
like this:

```
lisp_interpreter_reference.md, block 239: (round 2.5)
      doc says: 3
      got:      2
```

Here, either the example in the manual is out of date (fix the
manual), or the interpreter changed when it shouldn't have (fix the
code).

**Writing examples that the test can run.** The ` ```lisp ` blocks of a section (a `##` or `###` heading) run one after another,
in one environment, so a block can use what an earlier block of its section defined. A form that is meant to be an error says so,
in a comment on its line or on the line under it that begins "an error" or "raises": `(car '())   ; an error: car: ...`. A form that
uses a name that the document defines in a block that is not run with it (in another section, or a block that is not run at all)
stops its block, without failing. A block that needs what the tests don't have, the network or a window, is not run, by the words in it
(`_RISKY_BLOCK_WORDS` in `test_reference_doc.py`); one that is too slow, or that needs one that is not run, is marked with an HTML
comment, which a reader of the document does not see, on the line before it: `<!-- not run by the tests: it takes 40 seconds -->`.

## Adding your own builtins

**First, consider writing it in Lisp.** If a new function can be written in
Lisp using the existing builtins, put it in a `.lsp` file (like
`solver.lsp` or `model_utils.lsp`) and `(load ...)` it, or add it to
`init.lsp` so every session has it. No Python changes needed.

Write a builtin in Python when it needs something Lisp can't do: a Python
package, a network or file format, or speed on large data. The steps:

**1. Create a module** — a new file next to the others, e.g.
`lisp_mortgage_math.py`. Write each builtin as an ordinary Python function, and
end the file with a `BUILTINS` table:

```python
"""Mortgage math builtins: level-payment and remaining-balance."""

from lisp_core import LispError


def level_payment(annual_rate_pct, months, principal):
    """(level-payment rate months principal) -- the fixed monthly payment
    that pays off `principal` over `months` at an annual rate in percent."""
    if months <= 0:
        raise LispError("level-payment: months must be positive")
    r = annual_rate_pct / 1200.0
    if r == 0:
        return principal / months
    return principal * r / (1 - (1 + r) ** -months)


def remaining_balance(annual_rate_pct, months, principal, payments_made=0):
    """(remaining-balance rate months principal [payments-made]) -- the
    balance left after `payments-made` level payments (default 0)."""
    r = annual_rate_pct / 1200.0
    payment = level_payment(annual_rate_pct, months, principal)
    if r == 0:
        return principal - payment * payments_made
    growth = (1 + r) ** payments_made
    return principal * growth - payment * (growth - 1) / r


BUILTINS = {
    "level-payment": level_payment,
    "remaining-balance": remaining_balance,
}
```

**2. Register it** in `lisp_builtins.py`: import the module with the
others at the top of the file (`import lisp_mortgage_math`), and add one line to
`make_global_env()` next to the other modules' tables:

```python
    env.update(lisp_mortgage_math.BUILTINS)
```

**3. Try it** — restart the interpreter (or the Jupyter kernel):

```
(level-payment 6.0 360 100000)             ; => 599.5505251527569
(remaining-balance 6.0 360 100000 12)      ; => 98771.98828772324
```

A builtin that works on a whole vector should use numpy on the vector's
`items`, as the functions in `lisp_vector_math.py` do, rather than a
Python loop — that's what keeps it fast on millions of values.

**4. Document and test it** — add an entry to this reference, in the
section where it belongs, and a test to the file in `tests/` for that part. Any
`; =>` example you put in a ` ```lisp ` block here is checked by the test
suite, so the documentation can't drift out of date. Then run the tests
(see "Running the tests", above).

### What a builtin receives and returns

A builtin is called with its arguments already evaluated, as these Python
values (all defined in `lisp_core.py`):

| Lisp value | Python value |
|---|---|
| number | `int` or `float` |
| `#t` / `#f` | `True` / `False` — note that `'()` and `0` count as *true* in Lisp; only `#f` is false, so test with `x is not False` or `lisp_core.is_true(x)` |
| string | `LispString` (a `str` subclass) |
| symbol, keyword | `Symbol`, `Keyword` (also `str` subclasses) |
| list | a chain of `Pair` objects ending in `NIL` (which is `None`); convert with `pairs_to_list(p)` → Python list, and back with `list_to_pairs(items)` |
| vector | `LispVector`; its `.items` is a numpy array — use `.items.tolist()` for plain Python numbers, and `LispVector(python_list)` to build one |
| date | `LispDate`; its `.date` is a Python `datetime.date` |
| procedure | a Lisp procedure; call it with `apply_proc(f, [arg1, arg2])` |

A few conventions keep builtins consistent with the rest:

- **Errors:** raise `LispError("name: what went wrong")`. The message
  reaches the user just like any other Lisp error, and `catch-error` can
  catch it.
- **Optional arguments:** give the Python parameter a default value, as
  `sample=True` does above. Lisp passes arguments by position.
- **Returning nothing:** return `NIL`, the way `display` and `vector-set!`
  do.
- **Returning a string:** wrap it as `LispString(text)`, so Lisp sees a
  string rather than a symbol.
- **Optional Python packages:** import them inside `try: ... except
  ImportError:`, and have the builtin raise a `LispError` explaining what
  to install if it's missing (see how `lisp_tastytrade.py` handles the
  `tastytrade` package). That way the rest of the interpreter still starts
  without the package.
- **Naming:** Lisp names use dashes (`vector-mean`); a function that
  answers yes/no ends in `?` (`vector?`); one that changes its argument
  ends in `!` (`vector-set!`).

A builtin that needs its *environment* — to evaluate code, read a Lisp
variable, or write to the same place `display` does — can't be a plain
module-level function, because there's one environment per session. For
those, write a function that takes what it needs and returns a table,
the way `make_eval_builtins(env, out)` and
`lisp_charts.make_chart_builtins(plot)` do, and call it from
`make_global_env()`.
