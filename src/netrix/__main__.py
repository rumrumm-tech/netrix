"""Entry point: ``python -m netrix`` or the ``netrix`` console script."""

import sys


def main() -> int:
    """Start the desktop application and return its exit code."""
    from netrix.gui.application import run  # noqa: PLC0415  (keeps import cheap for --help)

    return run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
