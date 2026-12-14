import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))


@pytest.fixture(autouse=True)
def unpaced():
    """Each test starts with no questions sent, at the pace people start with, and no Stop left over from another event loop."""
    from draiml import engines, pace
    def clean():
        pace._sent.clear(), pace._busy.clear()
        pace.mode, engines._stop, engines._bonsai = "casual", None, None
    clean()
    yield
    clean()
