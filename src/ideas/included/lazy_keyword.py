"""
lazy keyword
=============

In Python 3.15, the ``lazy`` keyword was introduced, implementing
*PEP 810 - Explicit lazy imports*.


"""

import ast
import linecache
import sys
from ideas import create_hook
from token_utils import (
    get_logical_lines,
    IndentStack,
    pairwise,
    untokenize,
    sliding_window,
)

# Make "resolve" available to users of this code while
# allowing us to rename the private module
from ideas.included._lazy_importer import resolve  # noqa

CONSOLE_WARNING = True


def add_hook(**_kwargs):
    """Creates and automatically adds the import hook in sys.meta_path"""
    if sys.version_info >= (3, 15):
        return None
    hook = create_hook(transform_source=transform_source, name=__name__)
    return hook


def register_modified_source(filename: str, modified_source: str):
    """Register modified source for proper traceback display"""
    # When we modify the source by adding lines,
    # traceback might display the wrong error lines since they
    # retrieve the unmodified source from the disk.
    # This is meant to correct this.
    lines = [line + "\n" for line in modified_source.splitlines()]
    # Format: (size, mtime, lines, fullname)
    # Setting mtime to None prevents linecache from invalidating it against disk
    linecache.cache[filename] = (
        len(modified_source),
        None,
        lines,
        filename,
    )


def transform_source(source, filename="<string>", **_kwargs):
    """Transforms the source so that the lazy keyword is replaced
    by a context manager. Also use the context manager when a module
    is initially included in __lazy_modules__."""
    global CONSOLE_WARNING
    if filename.endswith("_lazy_importer.py"):
        return source
    if filename == "*Ideas Console*":
        if CONSOLE_WARNING:
            print("\nIMPORTANT: Code execution disabled in the console.\n")
            print("  Showing only the result of the code transformation.\n")
            CONSOLE_WARNING = False
    assert sys.version_info < (3, 15)

    # This source transformation will:
    # 1. raise a SyntaxError is the lazy keyword is used in an inappropriate context.
    # 2. Ensure that no statement will inserted before an encoding comment
    #    or the module docstring
    # 3. Ensure that any `from __future__ import ...` line present will not be
    #    preceded by other statements
    # 4. Replace the lazy keyword by the context manager "with lazy_importer():"
    #    ensuring that it is imported.
    # 5. Extract the fully qualified module names from either 'lazy import module.name ...'
    #    or 'lazy from module.name import ...' and ensure they are added to
    #    "__lazy_modules__"

    # get_logical_lines does not include comments nor empty lines.
    # Each line includes at least two tokens; the last token is a NEWLINE token
    lines = get_logical_lines(source)  # also remove comments and empty lines
    stack = IndentStack()
    lazy_importer_needed = False
    lazily_imported_modules = set()
    __lazy_modules__ = set()  # as included in original source
    new_lines = []
    insertion_index = -1

    for index, line in enumerate(lines):
        stack.update(line)
        first_token, second_token = line[0], line[1]
        if first_token.is_string():
            new_lines.append(line)
            continue

        # Identify where we might want to insert some code before any import
        # take place, but without affecting the docstring. Any inserted code
        # must occur after a "from __future__ import" statement if present.
        if insertion_index == -1:
            if first_token == "from" and second_token == "__future__":
                insertion_index = index + 1
                new_lines.append(line)
                continue
            else:
                insertion_index = index

        # Identify SyntaxErrors due to incorrect use of "lazy" according
        # to PEP 810. If using the idea's console, an error message will
        # be printed. Otherwise, a custom SyntaxError will be raised.
        lazy_line_found = False
        for prev, token, next_ in sliding_window(line, 3, prev=1):
            # allow "lazy" as module name as in "from lazy import ..."
            if prev != "from" and token == "lazy" and next_ == "import":
                if message := problematic_lazy_import(stack, line, filename):
                    return message
                line, lazily_imported_modules = convert_lazy_import(
                    line, lazily_imported_modules
                )
                lazy_importer_needed = True
                break
            elif token == "lazy" and next_ == "from":
                if message := problematic_lazy_from(stack, line, filename):
                    return message
                line, lazily_imported_modules = convert_lazy_from(
                    line, lazily_imported_modules
                )
                lazy_importer_needed = True
                break
        if lazy_line_found:
            lazy_importer_needed = True
            new_lines.append(line)
            continue

        if first_token == "__lazy_modules__":
            text = untokenize(line)
            value = text.split("=")[1].strip()
            container = set(ast.literal_eval(value))
            # Python might not care about spaces between names like "os . path"
            # but we do.
            for name in container:
                name = name.replace(" ", "")
                lazily_imported_modules.add(name)
                __lazy_modules__.add(name)
            continue

        # We require "import" and "from" to appear as the first token
        # on a line if "lazy" is not used and we want lazy import to take
        # place. Thus lines like
        #   if True: import module
        #   else: from other_module import something
        # will be left unchanged.

        inside_block = (
            stack.is_token_in_named_block(first_token, "try")
            or (first_token.string in ["try", "except", "finally"])
            or (
                stack.is_token_in_named_block(first_token, "class")
                or first_token == "class"
            )
            or (
                stack.is_token_in_named_block(first_token, "def")
                or stack.is_token_in_named_block(first_token, "async")
                or first_token.string in ["def", "async"]
            )
        )

        if first_token == "import" and __lazy_modules__ and not inside_block:
            module_name = ""
            for token in line[1:]:
                if token.string == "\n":
                    break
                module_name += token.string
            if "," in module_name:
                module_name = module_name.split(",")[0]
            if module_name in __lazy_modules__:  # lazy import without lazy keyword!
                first_token.string = "with lazy_importer(): import"
                lazy_importer_needed = True
            new_lines.append(line)
            continue

        if first_token == "from" and __lazy_modules__ and not inside_block:
            module_name = ""
            for token in line[1:]:
                if token.string == "import":
                    break
                module_name += token.string
            if module_name in __lazy_modules__:  # lazy import without lazy keyword!
                first_token.string = "with lazy_importer(): from"
                lazy_importer_needed = True
            new_lines.append(line)
            continue

        new_lines.append(line)

    if not lazy_importer_needed:
        return source

    import_line = "from ideas.included._lazy_importer import lazy_importer\n"
    lazy_modules_line = f"__lazy_modules__ = {repr(lazily_imported_modules)}\n"
    new_lines.insert(insertion_index, [import_line + lazy_modules_line])
    new_source = untokenize(new_lines)
    if filename == "*Ideas Console*":
        print(new_source)
        return "\n"

    register_modified_source(filename, new_source)
    return new_source


def convert_lazy_import(line, lazily_imported_modules):
    import_keyword_found = False
    module_name = ""
    for token in line:
        if token == "\n":
            break
        elif token == "lazy" and not import_keyword_found:
            token.string = "with lazy_importer():"
            continue
        elif token == "import":
            import_keyword_found = True
            continue
        elif import_keyword_found:
            module_name += token.string

    if "," in module_name:
        module_names = module_name.split(",")
    else:
        module_names = [module_name]
    for module_name in module_names:
        lazily_imported_modules.add(module_name)
    return line, lazily_imported_modules


def convert_lazy_from(line, lazily_imported_modules):
    module_name = ""
    from_keyword_found = False
    for token in line:
        if token.string == "import":
            break
        elif token == "lazy" and not from_keyword_found:
            token.string = "with lazy_importer():"
            continue
        elif token == "from":
            from_keyword_found = True
            continue
        elif from_keyword_found:
            module_name += token.string

    lazily_imported_modules.add(module_name)
    return line, lazily_imported_modules


# --- Note about SyntaxError ---
#
# As noted in PEP 810, lazy imports cannot occur within a function,
# within a class, or in a try/except code block: attempting to do so
# will result in a SyntaxError raised by the parser
#
# The code transformations we do are done at the token level, without
# using a traditional parser based on Python's grammar. As a result,
# to determine if a SyntaxError has occurred due to a misuse of the lazy
# keyword, we must use some heuristics relying on examining where
# the lazy keyword is used among other tokens.
#
# Using token_utils IndentStack, we can determine if a given line occurs
# within a code block. We make use of this information to catch some
# syntax errors.
# However, if the body of a code block is a single line, it can be instead
# written on the same line that would normally introduce the code block.
# For example, the two following definitions are completely equivalent
# for Python, but are treated differently when one does a tokenization and
# proceed line by line.
#
#    def test():
#         lazy import math  # syntax error
#
#    def test(): lazy import math  # syntax error


class LazySyntaxError(SyntaxError):
    """Class used to reproduce the specific syntax error messages produced by
    Python 3.15 and later when the lazy keyword is used in the wrong context."""

    def __init__(
        self,
        message: str,
        filename: str = "<string>",
        lineno: int = 1,
        offset: int = 1,
        text: str = "",
    ):
        super().__init__(message, (filename, lineno, offset, text))


def problematic_lazy_import(stack, line, filename):
    if filename != "*Ideas Console*":
        return _problematic_lazy_import(stack, line, filename)
    try:
        _problematic_lazy_import(stack, line, filename)
    except LazySyntaxError as exc:
        return str(exc)
    return False


def _problematic_lazy_import(stack, line, filename):
    """Raise SyntaxError when 'lazy import ...' is used incorrectly"""
    first_token = line[0]
    try:
        text = untokenize(line)
    except Exception:  # Should not happen
        text = "<source not available>"

    inside_try = stack.is_token_in_named_block(first_token, "try") or (
        first_token.string in ["try", "except", "finally"]
    )
    if inside_try:
        raise LazySyntaxError(
            "lazy import not allowed inside try/except blocks",
            filename=filename,
            lineno=first_token.start_row,
            offset=first_token.start_col,
            text=text,
        )

    inside_def = (
        stack.is_token_in_named_block(first_token, "def")
        or stack.is_token_in_named_block(first_token, "async")
        or first_token.string in ["def", "async"]
    )
    if inside_def:
        raise LazySyntaxError(
            "lazy import not allowed inside functions",
            filename=filename,
            lineno=first_token.start_row,
            offset=first_token.start_col,
            text=text,
        )

    inside_class = (
        stack.is_token_in_named_block(first_token, "class") or first_token == "class"
    )
    if inside_class:
        raise LazySyntaxError(
            "lazy import not allowed inside classes",
            filename=filename,
            lineno=first_token.start_row,
            offset=first_token.start_col,
            text=text,
        )


def problematic_lazy_from(stack, line, filename):
    if filename != "*Ideas Console*":
        return _problematic_lazy_from(stack, line, filename)
    try:
        _problematic_lazy_from(stack, line, filename)
    except LazySyntaxError as exc:
        return str(exc)
    return False


def _problematic_lazy_from(stack, line, filename):
    """Raise SyntaxError when 'lazy' is used incorrectly as noted in PEP 810"""
    first_token = line[0]
    try:
        text = untokenize(line)
    except Exception:
        text = "<source not available>"

    for token, next_ in pairwise(line):
        if token == "__future__" and next_ == "import":
            raise LazySyntaxError(
                "lazy from __future__ import is not allowed",
                filename=filename,
                lineno=first_token.start_row,
                offset=first_token.start_col,
                text=text,
            )
        elif token == "import" and next_ == "*":
            raise LazySyntaxError(
                "lazy from ... import * is not allowed",
                filename=filename,
                lineno=first_token.start_row,
                offset=first_token.start_col,
                text=text,
            )

    inside_try = stack.is_token_in_named_block(first_token, "try") or (
        first_token.string in ["try", "except", "finally"]
    )
    if inside_try:
        raise LazySyntaxError(
            "lazy from ... import not allowed inside try/except blocks",
            filename=filename,
            lineno=first_token.start_row,
            offset=first_token.start_col,
            text=text,
        )

    inside_def = (
        stack.is_token_in_named_block(first_token, "def")
        or stack.is_token_in_named_block(first_token, "async")
        or first_token.string in ["def", "async"]
    )
    if inside_def:
        raise LazySyntaxError(
            "lazy from ... import not allowed inside functions",
            filename=filename,
            lineno=first_token.start_row,
            offset=first_token.start_col,
            text=text,
        )

    inside_class = (
        stack.is_token_in_named_block(first_token, "class") or first_token == "class"
    )
    if inside_class:
        raise LazySyntaxError(
            "lazy from ... import not allowed inside classes",
            filename=filename,
            lineno=first_token.start_row,
            offset=first_token.start_col,
            text=text,
        )
