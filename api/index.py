"""Vercel serverless entry point for FieldPulse."""

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "app"))
sys.path.insert(0, str(BASE_DIR / "scripts"))

from server import FieldPulseHandler


class handler(FieldPulseHandler):
    pass
