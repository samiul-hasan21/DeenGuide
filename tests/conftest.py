import sys
from pathlib import Path

ROOT = str(Path(__file__).resolve().parent.parent)
if ROOT not in sys.path:          # lets tests import both `deenguide` and the root-level `api.py`
    sys.path.insert(0, ROOT)
