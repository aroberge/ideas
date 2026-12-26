import sys
__lazy_modules__ = {"json", "math"}
if 'json' in sys.modules:
    del sys.modules['json']
if 'math' in sys.modules:
    del sys.modules['math']

lazy import json

assert 'json' not in sys.modules
# First use triggers loading
result = json.dumps({"hello": "world"})
assert 'json' in sys.modules

lazy from math import pi, sin
assert 'math' not in sys.modules

zero = sin(pi)
assert 'math' in sys.modules
