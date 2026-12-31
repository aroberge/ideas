__lazy_modules__ = {"decimal", "math"}


def load_decimal():
    import decimal

    return decimal


try:
    from math import pi
except ImportError:
    pass


class Test:
    import decimal
