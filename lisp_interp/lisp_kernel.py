"""The "morris_lisp" Jupyter kernel: every cell is Lisp source. Install it
once with
    python3 install_lisp_kernel.py
then choose "morris_lisp" in Jupyter's kernel picker.

Output (charts, tables, Markdown) goes through lisp_jupyter.py. The kernel
subclasses IPythonKernel, not the bare Kernel class, because that sets up
the IPython shell that IPython.display.display() needs -- even though no
Python code is ever run through it.

Differences from a Python kernel:
  - An error shows the Lisp chain of calls that led to it, not a Python
    traceback. (A tail call replaces its caller's frame, shown as
    "[+N tail calls]".)
  - Tab completes a name from the names defined at the top level (not a
    function's own local variables), and Shift-Tab shows the help of the
    name at the cursor, as (help name) does (see lisp_help.py).
  - The debug REPL that (breakpoint) and (break f) open is made with ipywidgets:
    a text area and a Run button, with Continue and Abort, in the output of the
    running cell (see lisp_jupyter_debug.py). A debug hook that prints, and
    doesn't call (debug-repl), needs no widgets: see "Debugging" in
    lisp_interpreter_reference.md.
  - Widgets (ipywidgets, and ipydatagrid's grid for editing a table) are drawn by
    (display-widget w), or by a cell whose value is a widget (see lisp_widgets.py).
  - (abort) ends the cell with an "Aborted" error, and Kernel > Interrupt with an
    "Interrupted" one, which shows the Lisp calls that were running.
  - The whole cell is read before any of it runs, so a cell with a missing
    parenthesis does nothing, as a Python cell with a syntax error does.
  - A cell whose value is a table shows it as display-table does (its first
    20 rows). A list or vector shows only its first 100 elements.
  - The history variables _, __, ___, and _N (the result of cell N) are
    set in the Lisp environment by hand (see _record_history), since
    IPython only sets them for Python code.

As in a Python kernel, (read-line) -- Python's input() -- asks the notebook
for a line, which it shows a box to type in; do_execute arranges that."""
from __future__ import annotations

import os
import sys

# ipykernel makes matplotlib's default backend the notebook's own ("inline"),
# but only once the kernel has started, and lisp_jupyter (below) has imported
# matplotlib before then; matplotlib reads the setting when it's imported. The
# debug REPL's ipywidgets.interact asks matplotlib for its backend, and would
# be told the desktop one (macosx, on a Mac), which a kernel can't use. So make
# the setting first, as ipykernel would.
os.environ.setdefault("MPLBACKEND", "module://matplotlib_inline.backend_inline")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lisp_core import (LispAbort, LispError, NIL, Symbol, TOP_LEVEL_MAX_ITEMS, format_call_stack, format_lisp_traceback,
                       parse, seval, to_string)
import lisp_core
import lisp_help
import lisp_jupyter
import lisp_jupyter_debug
import lisp_tables
import lisp_widgets

from ipykernel.ipkernel import IPythonKernel


class LispKernel(IPythonKernel):
    implementation = "morris_lisp"
    implementation_version = "1.0"
    language_info = {
        "name": "scheme",              # closest match a Jupyter frontend/pygments/
        "version": "1.0",              # CodeMirror already ship built-in syntax
        "mimetype": "text/x-scheme",   # highlighting for -- this interpreter's
        "file_extension": ".lsp",      # actual syntax (#t/#f, #(...) vectors,
        "pygments_lexer": "scheme",    # '/`/, reader macros) is close enough
        "codemirror_mode": "scheme",   # to Scheme for this to look right.
    }
    banner = (
        "morris_lisp -- a CL-flavored Lisp for structured-finance modeling.\n"
        "Every cell is plain Lisp source. Charts render inline; "
        "(display-table ...) renders as a table.\n"
        "See lisp_interpreter_reference.md for the language and its general builtins,\n"
        "lisp_library_reference.md for data, charts, reports, and models,\n"
        "lisp_investment_manual.md for companies, bonds, options, and portfolios,\n"
        "lisp_cmo_manual.md for the structured-deal (CMO) model, and\n"
        "lisp_example_programs.md for programs and applications.\n"
        "(help name) shows the documentation of a name, and (apropos \"text\") looks for one."
    )

    # IPythonKernel.execution_count reads the IPython shell's counter and
    # ignores assignments. This kernel never runs code through the shell, so
    # that counter never moves and every cell would be numbered [1]. Keep our
    # own counter instead; _record_history uses it too.
    _execution_count = 0

    @property
    def execution_count(self):
        return self._execution_count

    @execution_count.setter
    def execution_count(self, value):
        self._execution_count = value

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        lisp_core.set_debug_repl(self.open_debug_repl)      # a notebook has no console to read

    @property
    def kernel_info(self):
        """What the kernel tells the notebook about itself: what any kernel says, less
        "kernel subshells". ipykernel 7 offers those, and JupyterLab would then have a
        click on a widget handled in another thread, while a cell is still running. The
        interpreter runs one thing at a time, and the debug REPL handles clicks itself."""
        info = dict(super().kernel_info)
        if "supported_features" in info:
            info["supported_features"] = [feature for feature in info["supported_features"] if feature != "kernel subshells"]
        return info

    def open_debug_repl(self, env, label, resume):
        """The debug REPL, when the program stops: made with ipywidgets, in the
        output of the running cell (see lisp_jupyter_debug.py)."""
        lisp_jupyter_debug.open_widget_debug_repl(self, env, label, resume)

    def do_execute(self, code, silent, store_history=True, user_expressions=None,
                    allow_stdin=False, *, cell_meta=None, cell_id=None):
        env = lisp_jupyter.get_env()
        result = NIL
        # While the cell runs, Python's input() -- which read-line uses -- asks
        # the notebook for a line, as it does in a Python notebook.
        self._forward_input(allow_stdin)
        try:
            forms = list(parse(code))           # the whole cell is read first, so a syntax error leaves it all undone
            for expr in forms:
                result = seval(expr, env)
        except LispAbort:
            return self._error_reply("Aborted", "the computation was abandoned by (abort)")
        except KeyboardInterrupt as e:
            calls = format_call_stack(getattr(e, "lisp_trace", None) or [], "Interrupted while running (most recent call last):")
            return self._error_reply("Interrupted", "the cell was stopped (Kernel > Interrupt)", calls)
        except LispError as e:
            return self._error_reply("LispError", str(e), format_lisp_traceback(e))
        except Exception as e:
            return self._error_reply(type(e).__name__, str(e), format_lisp_traceback(e))
        finally:
            self._restore_input()

        if not silent and result is not NIL:
            self._record_history(env, result)
            if lisp_widgets.is_widget(result):          # a cell whose value is a widget shows it, as in a Python notebook
                lisp_jupyter._notebook_widget(result)
            elif lisp_tables.is_table(result):          # and a table, as display-table shows it
                env[Symbol("display-table")](result)
            else:
                try:
                    text = to_string(result, TOP_LEVEL_MAX_ITEMS)
                except LispError as e:              # (a value that holds itself can't be printed)
                    return self._error_reply("LispError", str(e))
                self.send_response(self.iopub_socket, "execute_result", {
                    "execution_count": self.execution_count,
                    "data": {"text/plain": text},
                    "metadata": {},
                })

        return {
            "status": "ok",
            "execution_count": self.execution_count,
            "payload": [],
            "user_expressions": {},
        }

    def _record_history(self, env, result):
        """Set Jupyter's history variables in the Lisp environment: _ is the
        latest result, __ and ___ the two before it, and _N the result of
        execution N. Only a cell that produces a value counts, as in IPython."""
        env[Symbol("___")] = env.get(Symbol("__"), NIL)
        env[Symbol("__")] = env.get(Symbol("_"), NIL)
        env[Symbol("_")] = result
        env[Symbol("_%d" % self.execution_count)] = result

    def _error_reply(self, ename, evalue, lisp_traceback=""):
        """Show a Jupyter error box, and return the matching error reply. Its
        "traceback" is the Lisp chain of calls that led to the error (see
        lisp_core.format_lisp_traceback), then the error message."""
        traceback = lisp_traceback.splitlines() + ["%s: %s" % (ename, evalue)]
        self.send_response(self.iopub_socket, "error", {
            "ename": ename, "evalue": evalue, "traceback": traceback,
        })
        return {
            "status": "error",
            "execution_count": self.execution_count,
            "ename": ename, "evalue": evalue, "traceback": traceback,
        }

    def do_complete(self, code, cursor_pos):
        """Tab: the names defined at the top level that begin with the part of
        a name just before the cursor."""
        start = name_start(code, cursor_pos)
        prefix = code[start:cursor_pos]
        matches = lisp_help.completions(lisp_jupyter.get_env(), prefix) if prefix else []
        return {
            "status": "ok",
            "matches": matches,
            "cursor_start": start,
            "cursor_end": cursor_pos,
            "metadata": {},
        }

    def do_inspect(self, code, cursor_pos, detail_level=0, omit_sections=()):
        """Shift-Tab: the help of the name at the cursor (see lisp_help.py)."""
        start, end = name_start(code, cursor_pos), name_end(code, cursor_pos)
        text = lisp_help.documentation(lisp_jupyter.get_env(), code[start:end]) if end > start else None
        return {
            "status": "ok",
            "found": text is not None,
            "data": {"text/plain": text} if text is not None else {},
            "metadata": {},
        }


# The characters that end a name: what tokenize (lisp_core.py) stops a name at.
NAME_ENDS = " \t\r\n()'\"`,;"


def name_start(code, position):
    """Where the name that the position is in, or just after, begins."""
    start = position
    while start > 0 and code[start - 1] not in NAME_ENDS:
        start -= 1
    return start


def name_end(code, position):
    """Where the name that the position is in, or just before, ends."""
    end = position
    while end < len(code) and code[end] not in NAME_ENDS:
        end += 1
    return end


if __name__ == "__main__":
    from ipykernel.kernelapp import IPKernelApp
    IPKernelApp.launch_instance(kernel_class=LispKernel)
