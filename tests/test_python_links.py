"""Managed-Python link handling (os error 448 workaround)."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from model_manager.env_manager import find_managed_python, remove_python_links, venv_attempts


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        concrete = root / "cpython-3.12.7-windows-x86_64-none"
        concrete.mkdir()
        (concrete / "python.exe").write_bytes(b"x")
        newer = root / "cpython-3.12.9-windows-x86_64-none"
        newer.mkdir()
        (newer / "python.exe").write_bytes(b"x")
        link = root / "cpython-3.12-windows-x86_64-none"
        try:
            os.symlink(concrete, link, target_is_directory=True)
        except (OSError, NotImplementedError):
            link = None

        found = find_managed_python(root, "3.12")
        assert found == newer / "python.exe", found
        assert find_managed_python(root, "3.11") is None
        assert find_managed_python(root / "missing", "3.12") is None

        removed = remove_python_links(root)
        if link is not None:
            assert removed == [link.name], removed
            assert not link.exists()
        assert concrete.is_dir() and newer.is_dir()  # real folders untouched

    # uv venv has no --copies flag; attempts must only use supported flags,
    # concrete interpreter first, then the plain version form.
    attempts = venv_attempts("3.12", Path("D:/ShadowLab/Envs/mms_tts_ben"),
                              Path("D:/ShadowLab/Cache/python/cpython-3.12.16-windows-x86_64-none/python.exe"))
    assert attempts[0][0] == "venv" and attempts[0][1] == "--python"
    assert "cpython-3.12.16" in attempts[0][2]
    assert attempts[1] == ["venv", "--python", "3.12", "D:/ShadowLab/Envs/mms_tts_ben"]
    assert all("--copies" not in a for a in attempts)
    assert venv_attempts("3.12", "env") == [["venv", "--python", "3.12", "env"]]
    print("PYTHON LINKS OK")


if __name__ == "__main__":
    main()
