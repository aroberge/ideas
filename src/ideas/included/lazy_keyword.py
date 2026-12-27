"""
lazy keyword
=============

In Python 3.15, the ``lazy`` keyword was introduced, implementing
*PEP 810 - Explicit lazy imports*.


"""

import sys

NOT_FROM_INSIDE_CLASSES = "lazy from ... import not allowed inside classes"

from ideas import create_hook
import token_utils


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


def raise_if_syntax_error(stack, line, filename):
    """Raise SyntaxError when 'lazy' is used incorrectly as noted in PEP 810"""
    first_token, second_token = line[0], line[1]
    try:
        text = token_utils.untokenize(line)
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
            text = token_utils.untokenize(line)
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
            text = token_utils.untokenize(line)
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
            text = token_utils.untokenize(line)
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


def transform_source(source, filename="<string>", **_kwargs):
    """Transforms the source so that the lazy keyword is replaced
    by a context manager."""
    assert sys.version_info < (3, 15)

    lines = token_utils.get_logical_lines(source)
    stack = token_utils.IndentStack()
    lazy_importer_needed = False
    lazily_imported_modules = set([])

    new_lines = []
    for line in lines:
        stack.update(line)
        if len(line) <= 2:
            new_lines.append(line)
            continue
        if (first_token := line[0]) != "lazy":
            new_lines.append(line)
            continue
        second_token = line[1]
        if second_token.string not in ["import", "from"]:
            new_lines.append(line)
            continue

        raise_if_syntax_error(stack, line, filename)

        # first token is now "lazy" and second token is either "import" or "from"
        lazily_imported_modules.add(line[2].string)

        first_token.string = "with lazy_importer(): "
        lazy_importer_needed = True
        line[0] = first_token
        new_lines.append(line)

    new_source = token_utils.untokenize(new_lines)
    if lazy_importer_needed:
        import_line = "from ideas.included._lazy_importer import lazy_importer\n"
        lazily_imported_modules_line = ""
        if lazily_imported_modules:
            lazily_imported_modules_line = (
                f"__lazy_modules__ = {repr(lazily_imported_modules)}\n"
            )
        new_source = import_line + lazily_imported_modules_line + new_source
        print(new_source)
    return new_source


def add_hook(**_kwargs):
    """Creates and automatically adds the import hook in sys.meta_path"""
    if sys.version_info >= (3, 15):
        return None
    hook = create_hook(transform_source=transform_source, name=__name__)
    return hook
