"""Build the publish folder's PDF. Use --charts to rebuild the charts first."""

import argparse
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
RENDERER = ROOT.parent / ".agents/skills/render-brief-pdf/scripts/render.py"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--charts", action="store_true", help="rebuild the PNG charts before printing")
    if parser.parse_args().charts:
        for name in ("charts.py", "diagrams.py", "agent_manual.py"):
            subprocess.run([sys.executable, str(ROOT / "charts" / name)], check=True)
    return subprocess.run([sys.executable, str(RENDERER)]).returncode


if __name__ == "__main__":
    raise SystemExit(main())
