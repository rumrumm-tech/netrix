"""Entry point: ``python -m netrix`` or the ``netrix`` console script.

``netrix --recognize <image>`` prints what image recognition finds, without the GUI.
"""

import sys
from pathlib import Path


def recognize_command(image: str) -> int:
    from netrix.core.vision import recognize as vision  # noqa: PLC0415

    if not vision.available():
        print("image recognition is not installed", file=sys.stderr)
        return 2
    try:
        result = vision.recognize(Path(image))
    except (vision.ImageReadError, OSError) as exc:
        print(f"cannot read image: {exc}", file=sys.stderr)
        return 1
    for device in result.devices:
        print(f"device {device.hostname} {device.model_ref} {device.confidence:.2f}")
    for link in result.links:
        a, b = result.devices[link.a].hostname, result.devices[link.b].hostname
        print(f"link {a} {b} {link.confidence:.2f}")
    return 0


def main() -> int:
    """Start the desktop application and return its exit code."""
    if len(sys.argv) == 3 and sys.argv[1] == "--recognize":
        return recognize_command(sys.argv[2])
    from netrix.gui.application import run  # noqa: PLC0415  (keeps import cheap for --help)

    return run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
