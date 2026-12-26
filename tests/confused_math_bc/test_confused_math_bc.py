import sys
import pytest
from ideas.included import confused_math_bc
from ideas import remove_hook


@pytest.mark.skipif(sys.version_info > (3, 14), reason="Not yet working with 3.15+")
def test_simple_case():
    hook = confused_math_bc.add_hook()
    from . import confused_math  # noqa

    remove_hook(hook)
