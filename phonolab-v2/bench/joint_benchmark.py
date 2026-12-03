"""Wrapper: run the joint benchmark of this checkout against any phonolab package.

    python bench/joint_benchmark.py --output runs/joint-new.json
    python bench/joint_benchmark.py --package-root <old-checkout> --legacy --output runs/joint-old.json
"""

import importlib.util
import sys
from pathlib import Path

if __name__ == "__main__":
    source = Path(__file__).resolve().parents[1] / "phonolab" / "jointbench.py"
    spec = importlib.util.spec_from_file_location("_phonolab_jointbench", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.main()
