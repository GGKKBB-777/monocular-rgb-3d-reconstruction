"""Compile and run Scheme A in a separate directory. No prebuilt binaries needed."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description="Reproduce the calibrated RGB simulation on Windows.")
    parser.add_argument("--full", action="store_true", help="14 objects, 3 contrast diagnostics, viewer and verification")
    parser.add_argument("--output", type=Path, help="New output directory (default: build/box or build/full)")
    args = parser.parse_args()
    output = (args.output or ROOT / "build" / ("full" if args.full else "box")).resolve()
    if os.name != "nt":
        parser.error("Use 64-bit Windows with .NET Framework and Python 3.12.")
    csc = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    if not csc.is_file():
        parser.error(f"Missing .NET Framework compiler: {csc}")
    if output.exists():
        parser.error(f"Output already exists: {output}. Use --output with a new directory name.")
    output.mkdir(parents=True)
    for src in (ROOT / "src").iterdir():
        if src.is_file() and src.suffix in {".py", ".cs", ".js", ".html", ".cjs"}:
            shutil.copyfile(src, output / src.name)
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", PYTHONUTF8="1")
    subprocess.run([csc, "/nologo", "/optimize+", "/out:core.exe", "core.cs"], cwd=output, check=True)

    def run(*args):
        subprocess.run([sys.executable, "-B", *args], cwd=output, check=True, env=env)

    if args.full:
        run("run.py", "--capture")
        run("contrast.py")
        run("publish.py")
        run("verify.py")
        print("Open", output / "index.html")
    else:
        run("capture.py", "box")
        run("run.py", "box")
        print("Model:", output / "results/box/surface.ply")
        print("Metrics:", output / "results/box/metrics.json")


if __name__ == "__main__":
    main()
