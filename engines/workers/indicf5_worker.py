import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

STATE = {"model": None, "ref": None, "ref_text": "", "device": "cpu"}
SR = 24000  # IndicF5 / F5-TTS output sample rate


def load(req, emit):
    from transformers import AutoModel

    device = common.pick_device(req.get("device", "auto"))
    emit(message=f"Loading AI4Bharat IndicF5 (Bengali cloning) on {device}")
    # trust_remote_code: the model repo ships its own model.py / f5_tts code.
    model = AutoModel.from_pretrained(req["model_dir"], trust_remote_code=True)
    try:
        model = model.to(device)
    except Exception:
        pass
    STATE["model"] = model
    STATE["device"] = device
    return {"device": device}


def unload(req=None, emit=None):
    STATE["model"] = None
    common.free_memory()
    return {}


def set_voice(req, emit):
    STATE["ref"] = req.get("ref_audio")
    STATE["ref_text"] = req.get("ref_text") or ""
    return {"ref": STATE["ref"]}


def _chunks(text, limit=220):
    parts = re.split(r"(?<=[।.!?])\s+", text.strip())
    out, cur = [], ""
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if cur and len(cur) + 1 + len(part) > limit:
            out.append(cur)
            cur = part
        else:
            cur = f"{cur} {part}".strip()
    if cur:
        out.append(cur)
    return out


def synth(req, emit):
    import numpy as np
    import soundfile as sf

    if not STATE["ref"]:
        raise RuntimeError("Add a reference voice first (5-15 seconds, with its transcript)")
    if not STATE["ref_text"].strip():
        raise RuntimeError("IndicF5 needs the exact transcript of the reference recording. Edit the voice and add its transcript.")
    pieces = []
    for chunk in _chunks(req["text"]):
        audio = STATE["model"](chunk, ref_audio_path=STATE["ref"], ref_text=STATE["ref_text"])
        audio = np.asarray(audio)
        if audio.dtype == np.int16:
            audio = audio.astype(np.float32) / 32768.0
        pieces.append(common.to_numpy(audio))
        pieces.append(np.zeros(int(SR * 0.15), dtype="float32"))
    if not pieces:
        raise RuntimeError("No text to synthesize")
    audio = np.concatenate(pieces[:-1]) if len(pieces) > 1 else pieces[0]
    sf.write(req["out"], audio, SR)
    return {"sr": SR, "samples": int(audio.shape[0])}


def check(req, emit):
    info = common.torch_report()
    res = load(req, emit)
    info.update(res)
    unload()
    return info


def describe(req, emit):
    return {"info": common.torch_report()}


if __name__ == "__main__":
    common.serve({"load": load, "unload": unload, "set_voice": set_voice, "synth": synth, "check": check, "describe": describe})
