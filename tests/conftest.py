import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


@pytest.fixture
def session():
    from doom_core import DoomSession
    s = DoomSession()
    yield s
    s.close()
