import sys
from ideas.included import lazy_keyword

import pytest


def test_add_hook():
    hook = lazy_keyword.add_hook()
    if sys.version_info >= (3, 15):
        assert hook is None
    else:
        assert hook is not None


def test_null_test():
    null_test = "import math"
    assert null_test == lazy_keyword.transform_source(null_test)


def test_lazy_not_allowed_inside_functions():
    source = """def test():\n lazy import math"""
    with pytest.raises(
        SyntaxError, match="lazy import not allowed inside functions"
    ) as exc_info:
        exec(lazy_keyword.transform_source(source))

    source = """def test():\n lazy from math import pi"""
    with pytest.raises(
        SyntaxError, match="lazy from ... import not allowed inside functions"
    ) as exc_info:
        exec(lazy_keyword.transform_source(source))

    source = """async def test():\n lazy import math"""
    with pytest.raises(
        SyntaxError, match="lazy import not allowed inside functions"
    ) as exc_info:
        exec(lazy_keyword.transform_source(source))


def test_lazy_not_allowed_inside_classes():
    source = """class Test:\n lazy import math"""
    with pytest.raises(
        SyntaxError, match="lazy import not allowed inside classes"
    ) as exc_info:
        exec(lazy_keyword.transform_source(source))

    source = """class Test:\n lazy from math import pi"""
    with pytest.raises(
        SyntaxError, match="lazy from ... import not allowed inside classes"
    ) as exc_info:
        exec(lazy_keyword.transform_source(source))


def test_no_star_import():
    source = "lazy from something import *"
    with pytest.raises(
        SyntaxError,
        match=r"^lazy from ... import \* is not allowed",
    ) as exc_info:
        exec(lazy_keyword.transform_source(source))


def test_no_future_import():
    source = "lazy from __future__ import annotations"
    with pytest.raises(
        SyntaxError,
        match="lazy from __future__ import is not allowed",
    ) as exc_info:
        exec(lazy_keyword.transform_source(source))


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
        exec(lazy_keyword.transform_source(try_block_1))

    with pytest.raises(
        SyntaxError, match="lazy from ... import not allowed inside try/except blocks"
    ) as exc_info:
        exec(lazy_keyword.transform_source(try_block_2))


def test_simple_program():
    hook = lazy_keyword.add_hook()
    from . import lazy_example
    from math import isclose

    print(f"{lazy_example.zero=}")
    assert isclose(lazy_example.zero, 0.0, abs_tol=1e-8)
