import sys
from pathlib import Path


def resource_path(*parts):
    """Resolve bundled resources in local source and PyInstaller macOS apps."""
    module_dir = Path(__file__).resolve().parent
    candidates = [module_dir]

    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        bundle_path = Path(bundle_dir).resolve()
        candidates.extend(
            [
                bundle_path,
                bundle_path / "app",
                bundle_path.parent / "Resources" / "app",
                bundle_path.parent / "Resources",
            ]
        )

    executable = Path(sys.executable).resolve()
    for parent in executable.parents:
        if parent.name == "Contents":
            candidates.extend([parent / "Resources" / "app", parent / "Resources"])
            break

    for base in candidates:
        path = base.joinpath(*parts)
        if path.exists():
            return path

    return module_dir.joinpath(*parts)
