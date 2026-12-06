"""Tests use a throw-away database and output folder (never the real ones)."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_tmp = Path(tempfile.mkdtemp(prefix="itt_test_"))
(_tmp / "test.toml").write_text(
    f'[paths]\ndatabase = "{(_tmp / "t.sqlite").as_posix()}"\noutput_dir = "{(_tmp / "out").as_posix()}"\n'
    '[story]\nbackend = "builtin"\n')
os.environ["INTHISTOWN_CONFIG"] = str(_tmp / "test.toml")
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
