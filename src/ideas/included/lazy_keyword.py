"""
lazy keyword
=============

In Python 3.15, the ``lazy`` keyword was introduced, implementing
*PEP 810 - Explicit lazy imports*.


"""

import ast
import sys
from ideas import create_hook
from token_utils import get_logical_lines, IndentStack, pairwise, untokenize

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


def transform_source(source, filename="<string>", **_kwargs):
    """Transforms the source so that the lazy keyword is replaced
    by a context manager."""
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
    # 2. Ensure that any module docstring present will still be the first token
    #    after transformation
    # 3. Ensure that any `from __future__ import ...` line present will not be
    #    preceded by other statements
    # 4. Replace the lazy keyword by the context manager "with lazy_importer():"
    #    ensuring that it is imported.
    # 5. Extract the fully qualified module names from either 'lazy import module.name'
    #    or 'lazy from module.name import ...' and ensure it is added to
    #    "__lazy_modules__"

    # TODO: get proper module names for "lazy import mod1, mod2"

    lines = get_logical_lines(source)
    stack = IndentStack()
    lazy_importer_needed = False
    lazily_imported_modules = set()
    original__lazy_modules__ = set()
    new_lines = []
    insertion_index = 0

    for index, line in enumerate(lines):
        stack.update(line)
        if len(line) <= 2:  # comment or docstring ...
            new_lines.append(line)
            continue

        first_token, second_token = line[0], line[1]
        # Identify where we might want to insert some code before any import
        # take place, but without affecting the docstring or any encoding comment
        if insertion_index == 0:
            if first_token == "from" and second_token == "__future__":
                insertion_index = index + 1
                new_lines.append(line)
                continue
            else:
                insertion_index = index

        if first_token == "__lazy_modules__":
            text = untokenize(line)
            value = text.split("=")[1]
            container = set(ast.literal_eval(value))
            # Python might not care about spaces between names like "os . path"
            # but we do.
            for name in container:
                name = name.replace(" ", "")
                lazily_imported_modules.add(name)
                original__lazy_modules__.add(name)
            continue

        if first_token in ["def", "class", "async", "try", "except", "finally"]:
            # Guard against the possibility that we have a one liner like
            #    def test(): lazy import ...
            # which would be a syntax error which will be raised
            # unless we are using the Ideas Console
            if syntax_error_in_one_liner(line, filename):
                return "\n"
            new_lines.append(line)
            continue

        if first_token == "import":
            module_name = ""
            for token in line[1:]:
                if token.string == "\n":
                    break
                module_name += token.string
            # WARNING: This might not be right.
            # If we have "import mod1, mod2, ..." we only use "mod1"
            # to determine if they must be lazily imported.
            # This problem can be avoided if we use the lazy keyword
            # instead of relying on having "__lazy_modules__" defined
            # in the original source.
            if "," in module_name:
                module_name = module_name.split(",")[0]
            if (
                module_name in original__lazy_modules__
            ):  # lazy import without lazy keyword!
                first_token.string = "with lazy_importer(): import"
                lazy_importer_needed = True
            new_lines.append(line)
            continue

        if first_token == "from":
            module_name = ""
            for token in line[1:]:
                if token.string == "import":
                    break
                module_name += token.string
            if (
                module_name in original__lazy_modules__
            ):  # lazy import without lazy keyword!
                first_token.string = "with lazy_importer(): from"
                lazy_importer_needed = True
            new_lines.append(line)
            continue

        if first_token != "lazy":
            new_lines.append(line)
            continue
        if second_token.string not in ["import", "from"]:
            new_lines.append(line)
            continue

        # Ensure that we are not using a lazy import where it would be a SyntaxError
        if syntax_error_in_code_block(stack, line, filename):
            return "\n"

        # first token is now "lazy" and second token is either "import" or "from"
        module_name = ""
        for token in line[2:]:
            if token.string == "import" or token.string == "\n":
                break
            module_name += token.string

        if "," in module_name:
            module_names = module_name.split(",")
        else:
            module_names = [module_name]
        for module_name in module_names:
            lazily_imported_modules.add(module_name)

        first_token.string = "with lazy_importer():"
        lazy_importer_needed = True
        line[0] = first_token
        new_lines.append(line)

    if not lazy_importer_needed:
        return source

    import_line = "from ideas.included._lazy_importer import lazy_importer\n"
    lazily_imported_modules_line = ""
    if lazily_imported_modules:
        lazily_imported_modules_line = (
            f"__lazy_modules__ = {repr(lazily_imported_modules)}\n"
        )
    new_lines.insert(insertion_index, [import_line + lazily_imported_modules_line])
    new_source = untokenize(new_lines)
    if filename == "*Ideas Console*":
        print(new_source)
        return "\n"
    return new_source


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


def syntax_error_in_one_liner(line, filename):
    if filename != "*Ideas Console*":
        return _syntax_error_in_one_liner(line, filename)
    try:
        _syntax_error_in_one_liner(line, filename)
    except LazySyntaxError as exc:
        print(str(exc))
        return True
    return False


def _syntax_error_in_one_liner(line, filename):
    """Raise SyntaxError when 'lazy' is used incorrectly as noted in PEP 810"""
    # We are looking at preventing something like
    #   def test(): lazy import ...
    # We already know that the first token is in
    #  ["async", "def", "class", "try", "except", "finally"]
    first_token = line[0]
    try:
        text = untokenize(line)
    except Exception:
        text = "<source not available>"
    for token, next_ in pairwise(line):
        if token == "lazy" and next_ == "import":
            if first_token == "class":
                raise LazySyntaxError(
                    "lazy import not allowed inside classes",
                    filename=filename,
                    lineno=first_token.start_row,
                    offset=first_token.start_col,
                    text=text,
                )
            elif first_token == "def" or first_token == "async":
                raise LazySyntaxError(
                    "lazy import not allowed inside functions",
                    filename=filename,
                    lineno=first_token.start_row,
                    offset=first_token.start_col,
                    text=text,
                )
            else:
                raise LazySyntaxError(
                    "lazy import not allowed inside try/except blocks",
                    filename=filename,
                    lineno=first_token.start_row,
                    offset=first_token.start_col,
                    text=text,
                )
        elif token == "lazy" and next_ == "from":
            if first_token == "class":
                raise LazySyntaxError(
                    "lazy from ... import not allowed inside classes",
                    filename=filename,
                    lineno=first_token.start_row,
                    offset=first_token.start_col,
                    text=text,
                )
            elif first_token == "def" or first_token == "async":
                raise LazySyntaxError(
                    "lazy from ... import not allowed inside functions",
                    filename=filename,
                    lineno=first_token.start_row,
                    offset=first_token.start_col,
                    text=text,
                )
            else:
                raise LazySyntaxError(
                    "lazy from ... import not allowed inside try/except blocks",
                    filename=filename,
                    lineno=first_token.start_row,
                    offset=first_token.start_col,
                    text=text,
                )


def syntax_error_in_code_block(stack, line, filename):
    if filename != "*Ideas Console*":
        return _syntax_error_in_code_block(stack, line, filename)
    try:
        _syntax_error_in_code_block(stack, line, filename)
    except LazySyntaxError as exc:
        print(str(exc))
        return True
    return False


def _syntax_error_in_code_block(stack, line, filename):
    """Raise SyntaxError when 'lazy' is used incorrectly as noted in PEP 810"""
    first_token, second_token = line[0], line[1]
    try:
        text = untokenize(line)
    except Exception:
        text = "<source not available>"

    if first_token == "lazy" and second_token == "from":
        if len(line) > 3 and line[2] == "__future__" and line[3] == "import":
            raise LazySyntaxError(
                "lazy from __future__ import is not allowed",
                filename=filename,
                lineno=first_token.start_row,
                offset=first_token.start_col,
                text=text,
            )
        for token in line:
            if token == "*":
                raise LazySyntaxError(
                    "lazy from ... import * is not allowed",
                    filename=filename,
                    lineno=first_token.start_row,
                    offset=first_token.start_col,
                    text=text,
                )

    inside_def = stack.is_token_in_named_block(
        first_token, "def"
    ) or stack.is_token_in_named_block(first_token, "async")
    if inside_def:
        try:
            text = untokenize(line)
        except Exception:
            text = "<source not available>"
        if second_token == "import":
            raise LazySyntaxError(
                "lazy import not allowed inside functions",
                filename=filename,
                lineno=first_token.start_row,
                offset=first_token.start_col,
                text=text,
            )
        elif second_token == "from":
            raise LazySyntaxError(
                "lazy from ... import not allowed inside functions",
                filename=filename,
                lineno=first_token.start_row,
                offset=first_token.start_col,
                text=text,
            )

    inside_class = stack.is_token_in_named_block(first_token, "class")
    if inside_class:
        try:
            text = untokenize(line)
        except Exception:
            text = "<source not available>"
        if second_token == "import":
            raise LazySyntaxError(
                "lazy import not allowed inside classes",
                filename=filename,
                lineno=first_token.start_row,
                offset=first_token.start_col,
                text=text,
            )
        elif second_token == "from":
            raise LazySyntaxError(
                "lazy from ... import not allowed inside classes",
                filename=filename,
                lineno=first_token.start_row,
                offset=first_token.start_col,
                text=text,
            )

    inside_try = stack.is_token_in_named_block(first_token, "try")
    if inside_try:
        try:
            text = untokenize(line)
        except Exception:
            text = "<source not available>"
        if second_token == "import":
            raise LazySyntaxError(
                "lazy import not allowed inside try/except blocks",
                filename=filename,
                lineno=first_token.start_row,
                offset=first_token.start_col,
                text=text,
            )
        elif second_token == "from":
            raise LazySyntaxError(
                "lazy from ... import not allowed inside try/except blocks",
                filename=filename,
                lineno=first_token.start_row,
                offset=first_token.start_col,
                text=text,
            )
