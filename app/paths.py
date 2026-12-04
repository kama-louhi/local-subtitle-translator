"""Where the app keeps its data (works both from source and as a packaged exe)."""
import os
import sys
from pathlib import Path


def _home():
    if os.environ.get("YTT_HOME"):
        return Path(os.environ["YTT_HOME"])
    if not getattr(sys, "frozen", False):
        return Path(__file__).resolve().parent.parent  # the project folder, above app/
    exe_dir = Path(sys.executable).resolve().parent
    # built inside the project (project\dist\YTTranslator\): share the project's library and settings
    if exe_dir.parent.name.lower() == "dist" and (exe_dir.parent.parent / "data").is_dir():
        return exe_dir.parent.parent
    return exe_dir


HOME = _home()
