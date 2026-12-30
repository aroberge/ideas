import sys
if 'json' in sys.modules:
    del sys.modules['json']
if 'math' in sys.modules:
    del sys.modules['math']

lazy import math, json  # test with module names separated by commas

math_loaded = "math" in sys.modules
json_loaded = "json" in sys.modules

pi = math.pi
math_loaded_after = "math" in sys.modules
