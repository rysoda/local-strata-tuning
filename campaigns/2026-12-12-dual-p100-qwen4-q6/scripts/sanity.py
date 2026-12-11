"""Run the repository's Qwen4 7-check suite with the selected isolated configuration."""
import runpy
from pathlib import Path
repo=Path(__file__).resolve().parents[3]
runpy.run_path(str(repo/'campaigns/2026-12-11-p100-qwen4-ultra/scripts/sanity.py'),run_name='__main__')
