"""Run the lifecycle regression suite: python3 specs/run.py /path/to/luau

Each spec executes the real Library implementation against mocked Roblox
resources, so they can run in plain Luau (no Roblox runtime required).
"""
from pathlib import Path
import subprocess
import sys

SPECS = ["unload.py", "parenting.py", "threads.py", "hostgame.py", "validate.py", "assets.py", "addons.py", "atomic.py", "listing.py", "ignore.py", "purge.py", "tweens.py", "shared.py", "reload.py", "richtext.py", "cursor.py", "leak.py"]


def main() -> int:
    interpreter = sys.argv[1] if len(sys.argv) > 1 else "luau"
    here = Path(__file__).resolve().parent
    failed = []

    for spec in SPECS:
        path = here / spec
        if not path.exists():
            continue

        print(f"== {spec}")
        result = subprocess.run([sys.executable, str(path), interpreter])
        if result.returncode != 0:
            failed.append(spec)

    if failed:
        print(f"FAILED: {', '.join(failed)}")
        return 1

    print("PASS: all specs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
