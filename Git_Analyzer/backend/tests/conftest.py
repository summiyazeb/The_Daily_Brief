# test/conftest.py
# this file allows the path of git_analyzer to be fetched easily from other folder into tests folder
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))