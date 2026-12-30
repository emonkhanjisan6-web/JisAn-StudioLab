"""Catalog sanity: every entry loads, workers exist, Bangla TTS entries."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from model_manager.catalog import load_catalog


def main():
    catalog = load_catalog()
    assert len(catalog) == len(set(catalog)), "duplicate model ids"
    for m in catalog.values():
        assert m.worker, m.id
        assert (ROOT / "engines" / "workers" / m.worker).is_file(), (m.id, m.worker)
        assert m.repo and m.license and m.description, m.id

    ids = list(catalog)
    assert ids.index("mms_tts_ben") == ids.index("emtiazz_bangla_vits") + 1
    assert ids.index("indic_parler_tts") == ids.index("mms_tts_ben") + 1

    mms = catalog["mms_tts_ben"]
    assert mms.repo == "facebook/mms-tts-ben" and "CC-BY-NC" in mms.license
    assert mms.languages == ["bn"] and not mms.supports_cloning and not mms.needs_reference

    parler = catalog["indic_parler_tts"]
    assert parler.repo == "ai4bharat/indic-parler-tts" and parler.license == "Apache-2.0"
    assert [s[0] for s in parler.speakers] == ["Arjun", "Aditi"]
    assert parler.voice_mode == "speakers" and parler.supports_instruct
    assert "gated" in (parler.description + parler.notes).lower()

    assert ids.index("piper_bn_bd") == ids.index("indic_parler_tts") + 1
    assert ids.index("indicf5_bn") == ids.index("piper_bn_bd") + 1
    piper = catalog["piper_bn_bd"]
    assert piper.repo == "rhasspy/piper-voices" and len(piper.speakers) == 16
    assert piper.voice_mode == "speakers" and not piper.torch and not piper.supports_cloning
    f5 = catalog["indicf5_bn"]
    assert f5.repo == "ai4bharat/IndicF5" and f5.license.startswith("MIT")
    assert f5.supports_cloning and f5.needs_reference and f5.languages == ["bn"]
    assert "gated" in (f5.description + f5.notes).lower()
    assert len(catalog) == 20
    print("CATALOG OK", len(catalog))


if __name__ == "__main__":
    main()
