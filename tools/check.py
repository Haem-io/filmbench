"""Offline checks in an isolated interpreter with disposable scores."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab"
env = {k: os.environ[k] for k in ("HOME", "PATH", "TMPDIR") if k in os.environ}
env.update(PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
           OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2", HF_HUB_OFFLINE="1")

for p in LAB.rglob("*.py"):
    if not set(p.relative_to(LAB).parts) & {"cache", ".venv", "raw", "models"}:
        compile(p.read_bytes(), str(p), "exec")

subprocess.run([sys.executable, "-B", "demo_checks.py"], cwd=LAB, env=env, check=True)
subprocess.run([sys.executable, "-B", "participation/checks.py"], cwd=ROOT, env=env, check=True)
