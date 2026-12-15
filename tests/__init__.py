"""Wibblet tests. Run from the repo root:  python3 -m unittest -v

Every test runs against a throwaway data folder (WIBBLET_HOME), a throwaway Downloads folder
and a pet address nobody listens on, so your real XP, diary and Ricky are never touched."""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

_TMP = tempfile.mkdtemp(prefix="wibblet-test-")
os.environ["WIBBLET_HOME"] = os.path.join(_TMP, "home")
os.environ["WIBBLET_DOWNLOADS"] = os.path.join(_TMP, "Downloads")
os.environ["WIBBLET_PET_URL"] = "http://127.0.0.1:9"  # discard port: "Ricky isn't running"
os.makedirs(os.environ["WIBBLET_HOME"], exist_ok=True)
os.makedirs(os.environ["WIBBLET_DOWNLOADS"], exist_ok=True)
