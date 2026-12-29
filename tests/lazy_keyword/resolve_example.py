from ideas.included.lazy_keyword import resolve

lazy from decimal import Decimal

classes = [Decimal]
before_resolve = (type(classes[0]) is type)  # False on the fallback; True with native imports.
classes[0] = resolve(classes[0])
after_resolve = (type(classes[0]) is type)  # True on both.
