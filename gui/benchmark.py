"""Repeat real desktop runs against an instrumented reference checkout.

Example (with the full headless verifier running separately):
python -m gui.benchmark --reference packaging/out/b5-reference --label headless-load
The operator must state the actual background load; this does not manufacture it.
"""

import argparse
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--scenario", type=int, default=0, choices=range(11))
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    output = root / "gui" / "out" / "b5-benchmark" / args.label
    output.mkdir(parents=True, exist_ok=True)
    reference = args.reference.resolve()
    for repeat in range(args.repeats):
        # Alternate order to reduce systematic warm-up/thermal ordering bias.
        variants = [("before", reference), ("after", root)]
        if repeat % 2:
            variants.reverse()
        for variant, checkout in variants:
            name = f"{variant}-{repeat + 1}"
            target = output / f"{name}.json"
            subprocess.run([
                sys.executable, str(checkout / "gui" / "main.py"),
                "--scenario", str(args.scenario), "--profile",
                "--diagnostics", str(target), "--outdir", str(output / name),
                "--exit-on-complete",
            ], cwd=checkout, check=True, timeout=180)
            data = json.loads(target.read_text(encoding="utf-8"))
            if data["phase"] != "complete" or data["frames_processed"] != 600 or data["error"]:
                raise RuntimeError(f"Incomplete run: {name}")
            # Evidence exports retain reproducible relative destinations, not usernames.
            data["log_paths"] = [f"{name}/{Path(p).name}" for p in data["log_paths"]]
            data["context"] = args.label
            data["variant"] = variant
            target.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            print(f"{name}: display {data['display_fps']:.2f}, "
                  f"processing {data['processing_fps']:.2f} FPS", flush=True)


if __name__ == "__main__":
    main()
