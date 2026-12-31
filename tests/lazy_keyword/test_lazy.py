import sys
from ideas.included import lazy_keyword

import pytest


def transform_source(source):
    """This is used when we want to ensure that the result is identical
    for all Python versions; for example, we want to generate the same
    SyntaxError message when the lazy keyword is used incorrectly, whether
    or not the Python version allows the use of the lazy keyword."""
    if sys.version_info >= (3, 15):
        return source
    return lazy_keyword.transform_source(source)


def test_add_hook():
    hook = lazy_keyword.add_hook()
    if sys.version_info >= (3, 15):
        assert hook is None
    else:
        assert hook is not None


def test_null_test():
    null_test = "import math"
    assert null_test == transform_source(null_test)
    lazy_identifier_in_function = "def test():\n from lazy import something"
    assert lazy_identifier_in_function == transform_source(lazy_identifier_in_function)


def test_lazy_not_allowed_inside_functions():
    source = """def test():\n lazy import math"""
    with pytest.raises(
        SyntaxError, match="lazy import not allowed inside functions"
    ) as exc_info:
        exec(transform_source(source))

    source = """def test():\n lazy from math import pi"""
    with pytest.raises(
        SyntaxError, match="lazy from ... import not allowed inside functions"
    ) as exc_info:
        exec(transform_source(source))

    source = """async def test():\n lazy import math"""
    with pytest.raises(
        SyntaxError, match="lazy import not allowed inside functions"
    ) as exc_info:
        exec(transform_source(source))

    # Repeat the tests as one-liners, when we don't have a code block
    source = """def test(): lazy import math"""
    with pytest.raises(
        SyntaxError, match="lazy import not allowed inside functions"
    ) as exc_info:
        exec(transform_source(source))

    source = """def test(): lazy from math import pi #comment"""
    with pytest.raises(
        SyntaxError, match="lazy from ... import not allowed inside functions"
    ) as exc_info:
        exec(transform_source(source))

    source = """async def test(): lazy import math"""
    with pytest.raises(
        SyntaxError, match="lazy import not allowed inside functions"
    ) as exc_info:
        exec(transform_source(source))


def test_lazy_not_allowed_inside_classes():
    source = """class Test:\n lazy import math"""
    with pytest.raises(
        SyntaxError, match="lazy import not allowed inside classes"
    ) as exc_info:
        exec(transform_source(source))

    source = """class Test:\n lazy from math import pi"""
    with pytest.raises(
        SyntaxError, match="lazy from ... import not allowed inside classes"
    ) as exc_info:
        exec(transform_source(source))

    # Repeat the tests as one-liners, when we don't have a code block
    source = """class Test: lazy import math"""
    with pytest.raises(
        SyntaxError, match="lazy import not allowed inside classes"
    ) as exc_info:
        exec(transform_source(source))

    source = """class Test: lazy from math import pi"""
    with pytest.raises(
        SyntaxError, match="lazy from ... import not allowed inside classes"
    ) as exc_info:
        exec(transform_source(source))


def test_no_star_import():
    source = "lazy from something import *"
    with pytest.raises(
        SyntaxError,
        match=r"^lazy from ... import \* is not allowed",
    ) as exc_info:
        exec(transform_source(source))


def test_no_future_import():
    source = "lazy from __future__ import annotations"
    with pytest.raises(
        SyntaxError,
        match="lazy from __future__ import is not allowed",
    ) as exc_info:
        exec(transform_source(source))


try_block_1 = """
try:
    lazy import json
except Exception:
    pass
"""

try_block_2 = """
try:
    sys.modules # trigger the except block
except* Exception:
    lazy from sys import modules
"""


def test_lazy_not_allowed_inside_try_except_blocks():
    with pytest.raises(
        SyntaxError, match="lazy import not allowed inside try/except blocks"
    ) as exc_info:
        exec(transform_source(try_block_1))

    with pytest.raises(
        SyntaxError, match="lazy from ... import not allowed inside try/except blocks"
    ) as exc_info:
        exec(transform_source(try_block_2))


@pytest.mark.skipif(sys.version_info > (3, 14), reason="requires python3.14 or lower")
def test_import_before_first_statement():
    simple_docstring_in = """'''docstring'''
# comment
lazy import math
"""
    simple_docstring_out = """'''docstring'''
from ideas.included._lazy_importer import lazy_importer
__lazy_modules__ = {'math'}
with lazy_importer(): import math
"""
    assert simple_docstring_out == transform_source(simple_docstring_in)

    simple_docstring_with_future_statement_in = """'''docstring'''
from __future__ import annotations
lazy import math
"""
    simple_docstring_with_future_statement_out = """'''docstring'''
from __future__ import annotations
from ideas.included._lazy_importer import lazy_importer
__lazy_modules__ = {'math'}
with lazy_importer(): import math
"""
    assert simple_docstring_with_future_statement_out == transform_source(
        simple_docstring_with_future_statement_in
    )


@pytest.mark.skipif(sys.version_info > (3, 14), reason="requires python3.14 or lower")
def test_extract_module_name():
    source = "lazy import os.path"
    result = transform_source(source)
    assert "__lazy_modules__ = {'os.path'}" in result

    source = "lazy from os.path import pardir"
    result = transform_source(source)
    assert "__lazy_modules__ = {'os.path'}" in result


def test_simple_program():
    hook = lazy_keyword.add_hook()
    from . import lazy_example
    from math import isclose

    assert isclose(lazy_example.zero, 0.0, abs_tol=1e-8)


def test_resolve():
    hook = lazy_keyword.add_hook()
    from . import resolve_example

    if sys.version_info >= (3, 15):
        assert resolve_example.before_resolve
    else:
        assert not resolve_example.before_resolve
    assert resolve_example.after_resolve


@pytest.mark.skipif(sys.version_info > (3, 14), reason="requires python3.14 or lower")
def test_updating_existing_lazy_modules():
    source = """
__lazy_modules__ = {'math'}
lazy import json
"""
    result = transform_source(source)
    assert "{'math', 'json'}" in result or "{'json', 'math'}" in result


def test_lazy_import_via_lazy_modules_variable():
    hook = lazy_keyword.add_hook()
    from . import lazy_modules_example

    assert not lazy_modules_example.json_loaded
    assert lazy_modules_example.decimal_loaded
    assert not lazy_modules_example.math_loaded


def test_lazy_modules_separated_by_comma():
    hook = lazy_keyword.add_hook()
    from . import lazy_example2

    assert not lazy_example2.json_loaded
    assert not lazy_example2.math_loaded
    assert lazy_example2.math_loaded_after


def test_lazy_import_ignore_lazy_modules_variable():
    # This test verifies that even if a name is defined in __lazy_modules__,
    # it will not be lazily imported if the import statement is made within a
    # function body, class body or try/except code block
    #
    hook = lazy_keyword.add_hook()
    from . import lazy_modules_example2

    assert not hasattr(lazy_modules_example2, "lazy_importer")
