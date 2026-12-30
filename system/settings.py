import json
import os
from pathlib import Path

from system.frozen import _has_files, _remove_empty_dirs, bundle_dir, is_frozen, user_data_dir, user_local_dir

APP_DIR = bundle_dir()
CONFIG_DIR = user_data_dir() if is_frozen() else APP_DIR / "config"
SETTINGS_FILE = CONFIG_DIR / "settings.json"


APP_FOLDER = "JisAnStudioLab"
LEGACY_FOLDERS = ("ShadowLab", "LocalVoiceStudio")
LEGACY_FOLDER = LEGACY_FOLDERS[0]


def _base_drive():
    if os.name == "nt" and Path("D:/").exists():
        return Path("D:/")
    return None


def legacy_root():
    """An old-named data folder on the base drive that still needs renaming."""
    base = _base_drive()
    if base is None:
        return None
    if (base / APP_FOLDER).exists() and _has_files(base / APP_FOLDER):
        return None
    for name in LEGACY_FOLDERS:
        if (base / name).exists():
            return base / name
    return None


def _patch_pyvenv_cfg(envs_dir, old_root, new_root):
    if not envs_dir.exists():
        return
    pairs = [
        (str(old_root).replace("/", "\\"), str(new_root).replace("/", "\\")),
        (str(old_root).replace("\\", "/"), str(new_root).replace("\\", "/")),
    ]
    for cfg in envs_dir.glob("*/pyvenv.cfg"):
        try:
            text = cfg.read_text(encoding="utf-8", errors="replace")
            new = text
            for a, b in pairs:
                new = new.replace(a, b)
            if new != text:
                cfg.write_text(new, encoding="utf-8")
        except Exception:
            pass


def _remap_inside(data, old, new):
    for key in ("models_dir", "outputs_dir", "exports_dir"):
        v = data.get(key) or ""
        if v:
            try:
                rel = Path(v).relative_to(old)
            except ValueError:
                continue
            data[key] = str(new / rel)


def migrate_data_root(data):
    """Rename a legacy-named data_root (ShadowLab/LocalVoiceStudio) to
    JisAnStudioLab in place in the settings dict. Returns True if changed.

    Never loses data: if the rename fails (locked folder) the old path is
    kept; if both folders exist, the new one is used only when it already
    contains files, otherwise the empty new folder is removed and the old
    one renamed over it.
    """
    root_value = data.get("data_root") or ""
    if not root_value:
        return False
    old = Path(root_value)
    if old.name not in LEGACY_FOLDERS:
        return False
    new = old.parent / APP_FOLDER
    if not old.exists():
        # Nothing to move; just point at the correctly named folder.
        data["data_root"] = str(new)
        _remap_inside(data, old, new)
        return True
    if new.exists() and _has_files(new):
        data["data_root"] = str(new)
        _remap_inside(data, old, new)
        return True
    if new.exists() and not _remove_empty_dirs(new):
        return False
    try:
        old.rename(new)
    except Exception:
        return False
    _patch_pyvenv_cfg(new / "Envs", old, new)
    data["data_root"] = str(new)
    _remap_inside(data, old, new)
    return True


def _default_root():
    base = _base_drive()
    if base is None:
        return str(user_local_dir() if is_frozen() else APP_DIR / "data")
    legacy = legacy_root()
    if legacy is not None:
        return str(legacy)
    return str(base / APP_FOLDER)


DEFAULTS = {
    "data_root": "",
    "models_dir": "",
    "outputs_dir": "",
    "device": "auto",
    "precision": "bf16",
    "cpu_fallback": True,
    "torch_indexes": ["cu132", "cu130", "cu128", "cu126"],
    "hf_token": "",
    "mp3_bitrate": "192k",
    "sample_rate": 0,
    "paragraph_pause_ms": 700,
    "chunk_gap_ms": 250,
    "max_chunk_chars": 280,
    "last_language": "en",
    "star_prompt_enabled": False,
    "success_count": 0,
    "star_shown_count": 0,
    "star_last_shown": 0.0,
    "star_done": False,
    "first_run_done": False,
    "theme": "jisan_teal",
    "last_dark_theme": "jisan_teal",
    "sidebar_collapsed": False,
    "notify": True,
    "notify_sound": True,
    "exports_dir": "",
    "last_export_dir": "",
}


class Settings:
    def __init__(self):
        self.data = dict(DEFAULTS)
        self.load()

    def load(self):
        if SETTINGS_FILE.exists():
            try:
                self.data.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
            except Exception:
                pass
        if not self.data.get("data_root"):
            self.data["data_root"] = _default_root()
        if migrate_data_root(self.data):
            try:
                self.save()
            except Exception:
                pass
        self.ensure_dirs()

    def save(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")

    def get(self, key):
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key, value):
        self.data[key] = value

    @property
    def root(self):
        return Path(self.data["data_root"])

    @property
    def models_dir(self):
        return Path(self.data["models_dir"]) if self.data.get("models_dir") else self.root / "Models"

    @property
    def outputs_dir(self):
        return Path(self.data["outputs_dir"]) if self.data.get("outputs_dir") else self.root / "Outputs"

    @property
    def exports_dir(self):
        return Path(self.data["exports_dir"]) if self.data.get("exports_dir") else self.root / "Exports"

    @property
    def voices_dir(self):
        return self.root / "Voices"

    @property
    def envs_dir(self):
        return self.root / "Envs"

    @property
    def logs_dir(self):
        return self.root / "Logs"

    @property
    def cache_dir(self):
        return self.root / "Cache"

    def ensure_dirs(self):
        for p in (self.models_dir, self.outputs_dir, self.exports_dir, self.voices_dir, self.envs_dir, self.logs_dir, self.cache_dir):
            try:
                p.mkdir(parents=True, exist_ok=True)
            except Exception:
                pass
