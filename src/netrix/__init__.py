"""Netrix: network topology design, analysis and configuration assistant."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("netrix")
except PackageNotFoundError:  # running from a source tree without installation
    __version__ = "0.0.0+unknown"

APP_NAME = "Netrix"
APP_ID = "netrix"
TAGLINE = "Design. Connect. Configure."
