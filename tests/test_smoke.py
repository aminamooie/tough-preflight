from __future__ import annotations
import tough_preflight


def test_version():
    assert isinstance(tough_preflight.__version__, str) and tough_preflight.__version__
