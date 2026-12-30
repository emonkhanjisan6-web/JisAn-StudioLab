import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

STATE = {"tts": None, "voice": "female"}
SR = 24000


def _chunks(text, limit=300):
    parts = re.split(r"(?<=[।.!?])\s+", text)
    out, cur = [], ""
    for part in parts:
        part = part.strip()
        if not part:
            continue
        while len(part) > limit:
            cut = part.rfind(" ", 0, limit)
            cut = cut if cut > 0 else limit
            out.append(part[:cut].strip())
            part = part[cut:].strip()
        if cur and len(cur) + 1 + len(part) > limit:
            out.append(cur)
            cur = part
        else:
            cur = f"{cur} {part}".strip()
    if cur:
        out.append(cur)
    return out


def load(req, emit):
    # The model repo ships its own small Python package (indic_tiny_tts);
    # the catalog pins an exact revision so the code cannot change silently.
    # ONNX path: numpy + onnxruntime only, no PyTorch.
    model_dir = req["model_dir"]
    if model_dir not in sys.path:
        sys.path.insert(0, model_dir)
    from indic_tiny_tts import TinyTTSOnnx

    emit(message="Loading Indic Tiny TTS Bengali (female + male) on CPU")
    STATE["tts"] = TinyTTSOnnx.from_pretrained(model_dir)
    return {"device": "cpu"}


def unload(req=None, emit=None):
    STATE["tts"] = None
    common.free_memory()
    return {}


def set_voice(req, emit):
    name = str(req.get("speaker") or (req.get("voice") or {}).get("speaker") or "")
    STATE["voice"] = "male" if "male" in name.lower() and "female" not in name.lower() else "female"
    return {"speaker": STATE["voice"]}


def synth(req, emit):
    import numpy as np
    import soundfile as sf

    tts = STATE["tts"]
    if tts is None:
        raise RuntimeError("Indic Tiny TTS Bengali is not loaded")
    pieces = []
    for chunk in _chunks(req["text"].strip()):
        wav = tts.synthesize(chunk, voice=STATE["voice"])
        pieces.append(common.to_numpy(wav))
        pieces.append(np.zeros(int(SR * 0.15), dtype="float32"))
    if not pieces:
        raise RuntimeError("No text to synthesize")
    audio = np.concatenate(pieces[:-1]) if len(pieces) > 1 else pieces[0]
    sf.write(req["out"], audio, SR)
    return {"sr": SR, "samples": int(audio.shape[0])}


def check(req, emit):
    res = load(req, emit)
    unload()
    return res


def describe(req, emit):
    return {"info": {"device": "cpu", "speakers": ["female", "male"]}}


if __name__ == "__main__":
    common.serve({"load": load, "unload": unload, "set_voice": set_voice, "synth": synth, "check": check, "describe": describe})
