"""The functions for generators: a generator gives values one at a time, and works each one out only when it is asked for.

  generator-next     the next value
  generator-done?    whether there are no more
  generator->list    the values, or the first n of them, as a list
  generator-close!   give no more values, and run the cleanups that the generator is paused inside
  generator?         whether something is a generator

Generators are made by the macros define-generator and generator (in macros_init.lsp), which call %make-generator; and dolist and
loop go through one with %rest-of-items. The class, and how a generator is paused in the middle of its body, are in lisp_core.py, in
the section "Generators". "Generators" in lisp_interpreter_reference.md explains it all with examples.
"""

import itertools

from lisp_core import Generator, LispError, NIL, Pair, Procedure, _brief, list_to_pairs


def make_generator(name, body):
    """(%make-generator name body) -- a new generator, whose body is a procedure of one parameter, yield. The name is a symbol, or
    '() for none."""
    return Generator(None if name is NIL else str(name), body)


def require_generator(x, who):
    if isinstance(x, Generator):
        return
    hint = " -- calling the function gives you one, if it was made by define-generator" if isinstance(x, Procedure) else ""
    raise LispError("%s: expected a generator, not %s%s" % (who, _brief(x), hint))


def is_generator(x):
    """(generator? x) -- #t if x is a generator, which define-generator's functions return, and generator makes."""
    return isinstance(x, Generator)


def generator_next(generator, *default):
    """(generator-next g [default]) -- the next value of the generator g: runs its body as far as the next (yield value). When it
    has no more values, gives default; without a default, that is an error. (generator-done? g) tells you beforehand."""
    require_generator(generator, "generator-next")
    if len(default) > 1:
        raise LispError("generator-next: expected (generator-next g [default]), got %d arguments" % (1 + len(default)))
    if generator.has_next():
        return generator.take_next()
    if default:
        return default[0]
    raise LispError("generator-next: %s has no more values -- (generator-done? g) tells you beforehand, and "
                    "(generator-next g default) gives default instead of this error" % generator.description())


def generator_done(generator):
    """(generator-done? g) -- #t if the generator g has no more values, #f if it has. To find out, it runs g's body as far as the next
    (yield value), if it isn't there already; the value is kept, and generator-next gives it."""
    require_generator(generator, "generator-done?")
    return not generator.has_next()


def generator_to_list(generator, count=None):
    """(generator->list g [n]) -- the values that the generator g still has, as a list: all of them, or with n, no more than the
    first n. An endless generator needs the n. The values are used up; g goes on after them."""
    require_generator(generator, "generator->list")
    if count is not None and (isinstance(count, bool) or not isinstance(count, int) or count < 0):
        raise LispError("generator->list: the number of values must be a whole number, 0 or more, not %s" % _brief(count))
    return list_to_pairs(list(itertools.islice(generator, count)))


def generator_close(generator):
    """(generator-close! g) -- end the generator g before it has finished: it has no more values, and the cleanups of any
    unwind-protect that its body is paused inside (such as with-sqlite's, which closes the database) run now. Returns '(). A generator
    without such a cleanup can simply be left."""
    require_generator(generator, "generator-close!")
    generator.close()
    return NIL


def rest_of_items(pair):
    """(%rest-of-items pair) -- the cdr of pair, for a loop that goes through what is after it: a list, or a generator. A generator
    is asked for its next value here, and gives a pair of the value and the generator, or '() if it has no more, so that the loop
    sees something like a list, whose pairs are made one at a time."""
    rest = pair.cdr
    if not isinstance(rest, Generator):
        return rest
    return Pair(rest.take_next(), rest) if rest.has_next() else NIL


BUILTINS = {
    "%make-generator": make_generator,
    "generator?": is_generator,
    "generator-next": generator_next,
    "generator-done?": generator_done,
    "generator->list": generator_to_list,
    "generator-close!": generator_close,
    "%rest-of-items": rest_of_items,
}
