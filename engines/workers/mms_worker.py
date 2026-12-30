import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

STATE = {"model": None, "tokenizer": None, "device": "cpu"}

# Same decomposition the EMTIAZZ VITS worker applies: MMS vocab contains the
# decomposed forms of ড় / ঢ় / য়.
DECOMPOSE = {"\u09dc": "\u09a1\u09bc", "\u09dd": "\u09a2\u09bc", "\u09df": "\u09af\u09bc"}


def normalize(text):
    text = unicodedata.normalize("NFC", text)
    for k, v in DECOMPOSE.items():
        text = text.replace(k, v)
    return text.strip()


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
    from transformers import AutoTokenizer, VitsModel

    device = common.pick_device(req.get("device", "auto"))
    emit(message=f"Loading Meta MMS-TTS Bengali on {device}")
    STATE["tokenizer"] = AutoTokenizer.from_pretrained(req["model_dir"])
    STATE["model"] = VitsModel.from_pretrained(req["model_dir"]).to(device).eval()
    STATE["device"] = device
    return {"device": device}


def unload(req=None, emit=None):
    STATE["model"] = None
    STATE["tokenizer"] = None
    common.free_memory()
    return {}


def set_voice(req, emit):
    return {}  # single fixed voice, no cloning


def synth(req, emit):
    import numpy as np
    import soundfile as sf
    import torch

    model, tokenizer, device = STATE["model"], STATE["tokenizer"], STATE["device"]
    sr = int(model.config.sampling_rate)  # 16000 for mms-tts-ben
    pieces = []
    for chunk in _chunks(normalize(req["text"])):
        inputs = tokenizer(chunk, return_tensors="pt").to(device)
        with torch.no_grad():
            waveform = model(**inputs).waveform
        pieces.append(common.to_numpy(waveform))
        pieces.append(np.zeros(int(sr * 0.15), dtype="float32"))
    if not pieces:
        raise RuntimeError("No text to synthesize")
    audio = np.concatenate(pieces[:-1]) if len(pieces) > 1 else pieces[0]
    sf.write(req["out"], audio, sr)
    return {"sr": sr, "samples": int(audio.shape[0])}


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
