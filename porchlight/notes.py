"""Release notes for the porch page: the installed version's section of the CHANGELOG shipped inside the package."""
from __future__ import annotations

import re
from importlib import resources

from . import __version__

ALL_NOTES = "https://github.com/mutiny19/porchlight-openhop-plugin/blob/main/CHANGELOG.md"


def changelog() -> str:
    try:
        return resources.files("porchlight").joinpath("CHANGELOG.md").read_text(encoding="utf-8")
    except (OSError, ModuleNotFoundError, AttributeError):
        return ""


def section(version: str = __version__, text: str | None = None) -> str:
    """The notes under '## <version>', up to the next '## ' heading; '' if this version has none."""
    text = changelog() if text is None else text
    m = re.search(rf"^## {re.escape(version)}[ \t]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else ""


def view() -> dict:
    return {"version": __version__, "notes": section(), "all": ALL_NOTES}
