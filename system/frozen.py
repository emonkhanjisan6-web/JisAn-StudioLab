import os
import shutil
import sys
from pathlib import Path

APP_FOLDER_NAME = "JisAnStudioLab"
LEGACY_FOLDER_NAMES = ("ShadowLab", "LocalVoiceStudio")


def is_frozen():
    return bool(getattr(sys, "frozen", False))


def bundle_dir():
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


def _has_files(path):
    """True if the folder contains at least one real file (not just dirs)."""
    try:
        return any(p.is_file() for p in path.rglob("*"))
    except Exception:
        return False


def _remove_empty_dirs(path):
    """Remove a folder tree only if it contains no files. Returns success."""
    if _has_files(path):
        return False
    try:
        shutil.rmtree(path)
        return True
    except Exception:
        return False


def migrated_app_dir(base):
    """<base>/JisAnStudioLab, migrating a legacy ShadowLab folder if present.

    - New folder missing, legacy exists: rename legacy -> new (keeps
      settings.json / data). If the rename fails (locked), keep using the
      legacy folder so nothing is lost.
    - Both exist: prefer the new folder only if it actually has files;
      otherwise remove the empty new folder and rename the legacy one.
      If that fails, keep the legacy folder.
    - Neither exists: return the new path (created later by callers).
    """
    base = Path(base)
    new = base / APP_FOLDER_NAME
    legacy = next((base / name for name in LEGACY_FOLDER_NAMES if (base / name).exists()), None)
    if legacy is None:
        return new
    if not new.exists():
        try:
            legacy.rename(new)
            return new
        except Exception:
            return legacy
    if _has_files(new):
        # New folder already in use. If it has no settings.json but the
        # legacy one does, copy it over so preferences are not lost.
        try:
            if not (new / "settings.json").exists() and (legacy / "settings.json").exists():
                shutil.copy2(legacy / "settings.json", new / "settings.json")
        except Exception:
            pass
        return new
    if _remove_empty_dirs(new):
        try:
            legacy.rename(new)
            return new
        except Exception:
            return legacy
    return legacy


def user_data_dir():
    base = os.environ.get("APPDATA") or os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return migrated_app_dir(base)


def user_local_dir():
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return migrated_app_dir(base)


def bundled_uv():
    exe = "uv.exe" if os.name == "nt" else "uv"
    candidates = [bundle_dir() / exe, Path(sys.executable).parent / exe, Path(sys.executable).parent / "_internal" / exe]
    for c in candidates:
        if c.exists():
            return c
    return None
