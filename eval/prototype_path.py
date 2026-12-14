"""Importing this puts prototype/ on the import path, so eval/ reuses its code without copies."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROTOTYPE = str(ROOT / "prototype")
if PROTOTYPE not in sys.path:
    sys.path.insert(0, PROTOTYPE)
