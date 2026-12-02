import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP_DIR = ROOT / ".pytest_tmp"
TMP_DIR.mkdir(exist_ok=True)

os.environ["TMPDIR"] = str(TMP_DIR)
os.environ["TEMP"] = str(TMP_DIR)
os.environ["TMP"] = str(TMP_DIR)
tempfile.tempdir = str(TMP_DIR)
