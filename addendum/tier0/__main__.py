"""Write addendum/tier0/tier0.json from the released judgment files."""

from pathlib import Path

from addendum.tier0.localize import write

if __name__ == "__main__":
    path = write(Path(__file__).resolve().parents[2])
    print(path)
