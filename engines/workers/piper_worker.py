import os
import re
import sys
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

STATE = {"voice": None, "speaker": 0, "dir": None}
MODEL_FILE = os.path.join("bn", "bn_BD", "google", "medium", "bn_BD-google-medium.onnx")


def _find_model(d):
    cand = os.path.join(d, MODEL_FILE)
    if os.path.exists(cand):
        return cand
    for root, _dirs, files in os.walk(d):
        for f in files:
            if f.endswith(".onnx"):
                return os.path.join(root, f)
    raise RuntimeError("Piper voice model (.onnx) not found in the model folder")


def load(req, emit):
    from piper import PiperVoice

    d = req["model_dir"]
    emit(message="Loading Piper Bengali (bn_BD) on CPU")
    STATE["voice"] = PiperVoice.load(_find_model(d))
    STATE["dir"] = d
    return {"device": "cpu"}


def unload(req=None, emit=None):
    STATE["voice"] = None
    common.free_memory()
    return {}


def set_voice(req, emit):
    # Speakers mode: voice dict carries speaker name "Speaker N" (1-based in UI).
    name = str(req.get("speaker") or (req.get("voice") or {}).get("speaker") or "")
    m = re.search(r"(\d+)", name)
    STATE["speaker"] = max(0, int(m.group(1)) - 1) if m else 0
    return {"speaker": STATE["speaker"]}


def synth(req, emit):
    voice = STATE["voice"]
    text = req["text"].strip()
    if not text:
        raise RuntimeError("No text to synthesize")
    with wave.open(req["out"], "wb") as wav_file:
        try:
            voice.synthesize(text, wav_file, speaker_id=STATE["speaker"])
        except TypeError:
            # piper-tts >= 1.3 synthesis API
            from piper import SynthesisConfig

            voice.synthesize_wav(text, wav_file, syn_config=SynthesisConfig(speaker_id=STATE["speaker"]))
    with wave.open(req["out"], "rb") as w:
        return {"sr": w.getframerate(), "samples": w.getnframes()}


def check(req, emit):
    res = load(req, emit)
    unload()
    return res


def describe(req, emit):
    return {"info": {"device": "cpu", "speakers": 16}}


if __name__ == "__main__":
    common.serve({"load": load, "unload": unload, "set_voice": set_voice, "synth": synth, "check": check, "describe": describe})
