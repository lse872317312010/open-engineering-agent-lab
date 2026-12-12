"""Create a reproducible Python executable ZIP. No network or credentials required."""

import io
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
TARGET = HERE / "controller-clock.zip"


def build():
    data = io.BytesIO()
    with ZipFile(data, "w") as f:
        for name in [
            "__main__.py",
            "clock_input.py",
            "worker.py",
            "clock.patch",
            "contract.json",
            "test_clock_input.py",
        ]:
            f.writestr(
                ZipInfo(name),
                (HERE / name).read_bytes(),
                compress_type=ZIP_DEFLATED,
                compresslevel=9,
            )
    return data.getvalue()


if __name__ == "__main__":
    import sys

    if "--check" in sys.argv:
        if TARGET.read_bytes() != build():
            raise ValueError("stale adapter")
    else:
        TARGET.write_bytes(build())
