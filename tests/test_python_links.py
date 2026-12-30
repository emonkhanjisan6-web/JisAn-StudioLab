"""Managed-Python link handling (os error 448 workaround)."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from model_manager.env_manager import find_managed_python, remove_python_links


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
    print("PYTHON LINKS OK")


if __name__ == "__main__":
    main()
