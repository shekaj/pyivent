from __future__ import annotations

import pyivent
from pyivent import AutoDiscoverResult, auto_discover


def test_version() -> None:
    assert isinstance(pyivent.__version__, str)
    assert pyivent.__version__


def test_auto_discover_exports() -> None:
    assert pyivent.AutoDiscoverResult is AutoDiscoverResult
    assert pyivent.auto_discover is auto_discover
    assert "AutoDiscoverResult" in pyivent.__all__
    assert "auto_discover" in pyivent.__all__
