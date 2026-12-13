#!/usr/bin/env python3
import argparse
import os
import shlex
import subprocess
import sys
from pathlib import Path

import yaml


def main():
    """
    Launcher for official LeJEPA pretraining.
    Builds a foundation model from all unlabeled scroll data (Scrolls 1-4).
    """
    parser = argparse.ArgumentParser(
        description="Launch LeJEPA Foundation Model Pretraining."
    )
    parser.add_argument(
        "--execute", action="store_true", help="Actually execute the training command."
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    villa_src = root / "villa/vesuvius/src"
    data = root / "local_data"
    patterns = (
        "PHerc0125_Divisions/div_*/0",
        "PHerc0332_Divisions/div_*/0",
        "RealScroll_1/0",
        "RealScroll_4_Large/0",
    )
    volumes = sorted(
        {
            str(path)
            for pattern in patterns
            for path in data.glob(pattern)
            if path.is_dir()
        }
    )

    if not volumes:
        print("Warning: No unlabeled volumes found in local_data.")
        sys.exit(1)

    print(f"Found {len(volumes)} unlabeled volumes for Foundation Pretraining.")

    config = {
        "tr_setup": {
            "model_name": "lejepa_foundation_v1",
            "ckpt_out_base": "./checkpoints/self_supervised/",
            "tr_val_split": 0.95,
        },
        "model_config": {"patch_embed_size": [8, 8, 8]},
        "tr_config": {
            "trainer": "lejepa",
            "initial_lr": 5e-4,
            "weight_decay": 0.05,
            "batch_size": 2,
            "patch_size": [32, 128, 128],
            "max_epoch": 10,
            "lejepa_lambda": 0.02,
            "num_dataloader_workers": 4,
        },
        "dataset_config": {
            "data_format": "zarr",
            "num_workers": 4,
            "volumes": [{"image": v} for v in volumes],
        },
    }

    os.makedirs("./configs/self_supervised", exist_ok=True)
    config_path = "./configs/self_supervised/lejepa_config.yaml"

    with open(config_path, "w") as f:
        yaml.dump(config, f)

    print(f"LeJEPA Config written to {config_path}")

    # Command to run the official trainer CLI
    cmd = [
        sys.executable,
        str(villa_src / "vesuvius/models/training/cli.py"),
        "--config",
        config_path,
        "--trainer",
        "lejepa",
        "--max-epoch",
        "10",
    ]

    if args.execute:
        print("Executing training command...")
        # The child imports vesuvius from the same checkout as the CLI.
        env = os.environ.copy()
        inherited = env.get("PYTHONPATH")
        env["PYTHONPATH"] = str(villa_src) + (
            os.pathsep + inherited if inherited else ""
        )
        subprocess.run(cmd, check=True, env=env)
    else:
        print("Dry run. Use --execute to start pretraining:")
        print(
            f"PYTHONPATH={shlex.quote(str(villa_src))}${{PYTHONPATH:+:$PYTHONPATH}} {shlex.join(cmd)}"
        )


if __name__ == "__main__":
    main()
