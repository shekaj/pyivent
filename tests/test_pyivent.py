from __future__ import annotations

import pyivent


def test_version() -> None:
    assert isinstance(pyivent.__version__, str)
    assert pyivent.__version__
