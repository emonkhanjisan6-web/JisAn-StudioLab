"""Catalog sanity: every entry loads, workers exist, Bangla TTS entries."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from model_manager.catalog import load_catalog

# Gated models (HF terms + token needed, HTTP 401 for the user) must stay out.
GATED_REMOVED = ("indic_parler_tts", "indicf5_bn")


def main():
    catalog = load_catalog()
    assert len(catalog) == len(set(catalog)), "duplicate model ids"
    for m in catalog.values():
        assert m.worker, m.id
        assert (ROOT / "engines" / "workers" / m.worker).is_file(), (m.id, m.worker)
        assert m.repo and m.license and m.description, m.id
        assert "gated" not in (m.description + m.notes).lower(), m.id
    for gone in GATED_REMOVED:
        assert gone not in catalog, gone

    ids = list(catalog)
    assert ids.index("mms_tts_ben") == ids.index("emtiazz_bangla_vits") + 1
    assert ids.index("piper_bn_bd") == ids.index("mms_tts_ben") + 1
    assert ids.index("indic_tiny_bn") == ids.index("piper_bn_bd") + 1

    mms = catalog["mms_tts_ben"]
    assert mms.repo == "facebook/mms-tts-ben" and "CC-BY-NC" in mms.license
    assert mms.languages == ["bn"] and not mms.supports_cloning and not mms.needs_reference

    piper = catalog["piper_bn_bd"]
    assert piper.repo == "rhasspy/piper-voices" and len(piper.speakers) == 16
    assert piper.voice_mode == "speakers" and not piper.torch and not piper.supports_cloning

    tiny = catalog["indic_tiny_bn"]
    assert tiny.repo == "sulabhkatiyar/indic-tiny-tts-bengali" and "CC-BY 4.0" in tiny.license
    assert tiny.voice_mode == "speakers" and not tiny.torch and not tiny.supports_cloning
    assert [s[0] for s in tiny.speakers] == ["Female", "Male"]
    assert tiny.revision != "main", "repo ships code: revision must stay pinned"

    bangla_tts = [m.id for m in catalog.values() if m.kind == "tts" and "bn" in m.languages]
    assert bangla_tts == ["banglabox_chatterbox", "emtiazz_bangla_vits", "mms_tts_ben", "piper_bn_bd", "indic_tiny_bn"], bangla_tts
    assert len(catalog) == 19
    print("CATALOG OK", len(catalog))


if __name__ == "__main__":
    main()
