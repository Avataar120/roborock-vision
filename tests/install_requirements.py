"""Install what the tested parts of Home Assistant need, in the versions it asks for."""

import json
import subprocess
import sys
from pathlib import Path

import homeassistant

COMPONENTS = Path(homeassistant.__file__).parent / "components"


def requirements(name: str, seen: set[str]) -> set[str]:
    """Return the requirements of a component and of its dependencies."""
    if name in seen:
        return set()
    seen.add(name)
    manifest = json.loads((COMPONENTS / name / "manifest.json").read_text("utf-8"))
    found = set(manifest.get("requirements", []))
    for other in manifest.get("dependencies", []):
        found |= requirements(other, seen)
    return found


if __name__ == "__main__":
    seen: set[str] = set()
    wanted: set[str] = set()
    for component in (
        "bluetooth",
        "camera",
        "frontend",
        "lovelace",
        "roborock",
        "stream",
    ):
        wanted |= requirements(component, seen)
    subprocess.check_call([*sys.argv[1:], *sorted(wanted)])
