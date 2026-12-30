"""Custom models: validation, persistence/merge, local folder import."""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from model_manager import custom
from model_manager.catalog import load_catalog
from model_manager.status import files_complete


def expect_error(fn):
    try:
        fn()
    except custom.CustomModelError:
        return
    raise AssertionError("expected CustomModelError")


def main():
    # Repo ID validation, incl. pasted URLs.
    assert custom.validate_repo_id("facebook/mms-tts-ben") == "facebook/mms-tts-ben"
    assert custom.validate_repo_id("https://huggingface.co/facebook/mms-tts-ben") == "facebook/mms-tts-ben"
    assert custom.validate_repo_id("https://huggingface.co/rhasspy/piper-voices/tree/main") == "rhasspy/piper-voices"
    for bad in ("", "no-slash", "a/b/c", "has space/model", "../evil"):
        expect_error(lambda b=bad: custom.validate_repo_id(b))

    entry = custom.build_entry("Amar Voice", "mms", "bn", repo="facebook/mms-tts-ben", license_text="CC-BY-NC")
    assert entry["id"] == "custom_mms_tts_ben" and entry["worker"] == "mms_worker.py"
    assert entry["kind"] == "tts" and entry["custom"] is True
    expect_error(lambda: custom.build_entry("", "mms", "bn"))
    expect_error(lambda: custom.build_entry("X", "nope", "bn"))
    expect_error(lambda: custom.build_entry("X", "mms", "fr"))

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        settings = SimpleNamespace(root=root, models_dir=root / "Models")
        catalog = load_catalog()
        custom.add_custom_entry(settings, catalog, entry)
        expect_error(lambda: custom.add_custom_entry(settings, catalog, entry))  # duplicate

        merged = load_catalog(custom.custom_file(settings))
        assert "custom_mms_tts_ben" in merged and merged["custom_mms_tts_ben"].custom
        assert len(merged) == len(catalog) + 1

        # Local folder import: copied + manifest complete (no download needed).
        src = root / "downloaded" / "my-piper"
        src.mkdir(parents=True)
        (src / "voice.onnx").write_bytes(b"onnx-bytes")
        (src / "voice.onnx.json").write_text("{}", encoding="utf-8")
        local = custom.build_entry("My Piper", "piper", "bn")
        dest = custom.import_local_folder(settings, local, src)
        assert (dest / "voice.onnx").read_bytes() == b"onnx-bytes"
        assert files_complete(dest)
        expect_error(lambda: custom.import_local_folder(settings, local, src))  # exists
        expect_error(lambda: custom.import_local_folder(settings, local, root / "missing"))

        custom.add_custom_entry(settings, merged, local)
        custom.remove_custom_entry(settings, local["id"])
        assert local["id"] not in [e["id"] for e in custom.load_custom_entries(custom.custom_file(settings))]
    print("CUSTOM MODELS OK")


if __name__ == "__main__":
    main()
