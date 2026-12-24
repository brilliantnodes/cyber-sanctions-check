"""Rehearsal build: the same contract, but the two readings of a removal must be 60 seconds apart in place of 24 hours. It lets the whole path to a
release run on Studio in one sitting, with the Treasury's real files. Never use this build for real payments."""
from pathlib import Path

DAY, MINUTE = "WAIT = 86400 ", "WAIT = 60    "


def build() -> str:
    src = (Path(__file__).resolve().parents[1] / "contracts" / "cyber_sanctions_check.py").read_text()
    assert src.count("\n" + DAY) == 1
    return src.replace("\n" + DAY, "\n" + MINUTE)


if __name__ == "__main__":
    print(build(), end="")
