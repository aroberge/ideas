# Demonstrate how lazy import is done without the lazy keyword
# as long as module names are defined in __lazy_modules__
import sys

if "json" in sys.modules:
    del sys.modules["json"]
if "decimal" in sys.modules:
    del sys.modules["decimal"]
if "math" in sys.modules:
    del sys.modules["math"]

__lazy_modules__ = {"json", "math"}

import json
import decimal
from math import pi

json_loaded = "json" in sys.modules  # False, since lazily imported
decimal_loaded = "decimal" in sys.modules  # True, since imported normally
math_loaded = "math" in sys.modules  # False, since lazily imported
