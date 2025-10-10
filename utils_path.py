import os
import sys

def resource_path(relpath: str) -> str:
    """Resolve resource paths for both dev and frozen PyInstaller builds."""
    if getattr(sys, "frozen", False):  # Running inside PyInstaller .app
        base = os.path.dirname(sys.executable)  # .../Contents/MacOS
        res_dir = os.path.abspath(os.path.join(base, "..", "Resources"))
        cand = os.path.join(res_dir, relpath)
        if os.path.exists(cand):
            return cand
        cand2 = os.path.join(res_dir, "Resources", relpath)
        if os.path.exists(cand2):
            return cand2
        return os.path.join(base, relpath)
    return os.path.join(os.path.abspath(os.path.dirname(__file__)), relpath)