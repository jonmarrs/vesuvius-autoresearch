"""Run the staged ScrollGT CLI and capture versions in the scoring process."""

import json
import platform
import runpy
import sys
from pathlib import Path


def main():
    runtime_path = Path(sys.argv.pop(1))
    try:
        runpy.run_module("scrollgt.cli", run_name="__main__", alter_sys=True)
    except SystemExit as exc:
        if exc.code not in (None, 0):
            raise

    # Do not import unused packages or infer versions from the parent process.
    runtime = {"python": platform.python_version()}
    for name, module in (
        ("numpy", "numpy"),
        ("scipy", "scipy"),
        ("scikit-learn", "sklearn"),
        ("pillow", "PIL"),
    ):
        runtime[name] = getattr(sys.modules.get(module), "__version__", None)
    runtime_path.write_text(json.dumps(runtime))


if __name__ == "__main__":
    main()
