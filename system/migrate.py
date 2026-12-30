import os
import subprocess
from pathlib import Path

from system.frozen import _has_files, _remove_empty_dirs
from system.settings import APP_FOLDER, LEGACY_FOLDERS, _patch_pyvenv_cfg, _remap_inside, legacy_root


def _check_envs(envs_dir):
    bad = []
    if not envs_dir.exists():
        return bad
    for d in envs_dir.iterdir():
        py = d / "Scripts" / "python.exe" if os.name == "nt" else d / "bin" / "python"
        if py.exists():
            try:
                r = subprocess.run([str(py), "-c", "print(1)"], capture_output=True, timeout=60)
                if r.returncode != 0:
                    bad.append(d.name)
            except Exception:
                bad.append(d.name)
    return bad


def migrate_legacy(settings):
    """Manual rename of an old ShadowLab/LocalVoiceStudio data folder to
    JisAnStudioLab (auto-migration on load normally handles this; this is
    the Settings button for when the folder was locked at startup)."""
    root = Path(settings.data.get("data_root") or "")
    if root.name in LEGACY_FOLDERS and root.exists():
        old = root
    else:
        old = legacy_root()
    if old is None:
        return False, "No old folder to rename."
    new = old.parent / APP_FOLDER
    if new.exists() and _has_files(new):
        settings.set("data_root", str(new))
        _remap_inside(settings.data, old, new)
        settings.save()
        return True, f"Your data folder is now {new}"
    if new.exists() and not _remove_empty_dirs(new):
        return False, f"Could not remove the empty {new} folder. Close any running work and try again."
    try:
        old.rename(new)
    except Exception as e:
        return False, f"Could not rename the folder: {e}"
    _patch_pyvenv_cfg(new / "Envs", old, new)
    bad = _check_envs(new / "Envs")
    if bad:
        _patch_pyvenv_cfg(new / "Envs", new, old)
        try:
            new.rename(old)
        except Exception:
            pass
        return False, "Some model environments did not start after the move (" + ", ".join(bad) + "). Nothing was changed."
    settings.set("data_root", str(new))
    _remap_inside(settings.data, old, new)
    settings.save()
    return True, f"Your data folder is now {new}"
