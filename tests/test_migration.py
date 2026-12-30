"""Data/config folder rename ShadowLab -> JisAnStudioLab migration."""
import os
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from system import frozen
from system.settings import migrate_data_root


def _mk(root, files=("Models/m/model.bin", "Voices/v/reference.wav")):
    for rel in files:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x")
    return root


def main():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)

        # 1. Old folder only -> renamed, subdirs remapped, pyvenv patched.
        old = _mk(base / "a" / "ShadowLab")
        cfg = old / "Envs" / "m" / "pyvenv.cfg"
        cfg.parent.mkdir(parents=True)
        cfg.write_text(f"home = {old}\\Cache\\python\n", encoding="utf-8")
        data = {"data_root": str(old), "models_dir": str(old / "Models"),
                "outputs_dir": "E:/elsewhere", "exports_dir": ""}
        assert migrate_data_root(data) is True
        new = base / "a" / "JisAnStudioLab"
        assert data["data_root"] == str(new) and (new / "Models/m/model.bin").exists()
        assert not old.exists()
        assert data["models_dir"] == str(new / "Models")
        assert data["outputs_dir"] == "E:/elsewhere"  # outside old root: untouched
        assert str(new) in (new / "Envs/m/pyvenv.cfg").read_text()

        # 2. LocalVoiceStudio also migrates.
        old2 = _mk(base / "b" / "LocalVoiceStudio")
        data = {"data_root": str(old2)}
        assert migrate_data_root(data) is True
        assert data["data_root"] == str(base / "b" / "JisAnStudioLab")

        # 3. Both exist, new has files -> prefer new, old left untouched.
        old3 = _mk(base / "c" / "ShadowLab")
        new3 = _mk(base / "c" / "JisAnStudioLab", ("Models/other.bin",))
        data = {"data_root": str(old3)}
        assert migrate_data_root(data) is True
        assert data["data_root"] == str(new3) and old3.exists()

        # 4. Both exist, new only empty dirs -> empty new removed, old renamed.
        old4 = _mk(base / "d" / "ShadowLab")
        (base / "d" / "JisAnStudioLab" / "Models").mkdir(parents=True)
        data = {"data_root": str(old4)}
        assert migrate_data_root(data) is True
        assert (base / "d" / "JisAnStudioLab" / "Voices/v/reference.wav").exists()
        assert not old4.exists()

        # 5. Rename failure (locked) -> keep old path, no crash, no change.
        old5 = _mk(base / "e" / "ShadowLab")
        data = {"data_root": str(old5)}
        with mock.patch.object(Path, "rename", side_effect=OSError("locked")):
            assert migrate_data_root(data) is False
        assert data["data_root"] == str(old5) and old5.exists()

        # 6. Already-new / custom name / missing old folder.
        data = {"data_root": str(base / "f" / "JisAnStudioLab")}
        assert migrate_data_root(data) is False
        data = {"data_root": str(base / "g" / "MyStuff")}
        assert migrate_data_root(data) is False
        data = {"data_root": str(base / "h" / "ShadowLab")}  # does not exist
        assert migrate_data_root(data) is True
        assert data["data_root"] == str(base / "h" / "JisAnStudioLab")

        # 7. Config dir migration (frozen.user_data_dir).
        appdata = base / "appdata"
        _mk(appdata / "ShadowLab", ("settings.json",))
        with mock.patch.dict(os.environ, {"APPDATA": str(appdata)}):
            assert frozen.user_data_dir() == appdata / "JisAnStudioLab"
        assert (appdata / "JisAnStudioLab" / "settings.json").exists()
        assert not (appdata / "ShadowLab").exists()

        # 8. Config: both exist, new has files but no settings -> copy settings.
        appdata2 = base / "appdata2"
        _mk(appdata2 / "ShadowLab", ("settings.json",))
        _mk(appdata2 / "JisAnStudioLab", ("other.txt",))
        with mock.patch.dict(os.environ, {"APPDATA": str(appdata2)}):
            assert frozen.user_data_dir() == appdata2 / "JisAnStudioLab"
        assert (appdata2 / "JisAnStudioLab" / "settings.json").exists()

        # 9. Config rename failure -> keep legacy dir.
        appdata3 = base / "appdata3"
        _mk(appdata3 / "ShadowLab", ("settings.json",))
        with mock.patch.dict(os.environ, {"APPDATA": str(appdata3)}), \
                mock.patch.object(Path, "rename", side_effect=OSError("locked")):
            assert frozen.user_data_dir() == appdata3 / "ShadowLab"

    print("MIGRATION OK")


if __name__ == "__main__":
    main()
