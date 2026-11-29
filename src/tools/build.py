"""Package anki_buddy/ into dist/anki_buddy.ankiaddon (a zip with manifest.json at its root).

Run from the project root:  python3 tools/build.py
"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "anki_buddy"
OUT = ROOT / "dist" / "anki_buddy.ankiaddon"


def main():
    OUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(SRC.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc" and path.name != ".DS_Store":
                zf.write(path, path.relative_to(SRC).as_posix())
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
