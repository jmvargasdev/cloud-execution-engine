"""Stage the pinned binary in the function bundle, never under public/."""
from pathlib import Path
import tempfile

from cee.stockfish_provision import provision


def main():
    dest = Path("_engine")
    dest.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest, prefix=".stage-") as path:
        binary = provision(Path(path))
        binary.chmod(0o555)
        binary.replace(dest / "stockfish")


if __name__ == "__main__":
    main()
