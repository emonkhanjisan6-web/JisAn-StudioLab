import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

STATE = {"model": None, "prompt_tok": None, "desc_tok": None, "device": "cpu",
         "speaker": "Arjun", "instruct": ""}

DEFAULT_DESCRIPTION = (
    "{speaker} speaks Bengali in a clear, natural voice at a moderate pace "
    "with very clear audio."
)


def _chunks(text, limit=200):
    parts = re.split(r"(?<=[।.!?])\s+", text.strip())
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
    from parler_tts import ParlerTTSForConditionalGeneration
    from transformers import AutoTokenizer

    device = common.pick_device(req.get("device", "auto"))
    dtype = common.torch_dtype("fp16" if device == "cuda" else "fp32", device)
    emit(message=f"Loading AI4Bharat Indic Parler-TTS on {device}")
    model = ParlerTTSForConditionalGeneration.from_pretrained(
        req["model_dir"], torch_dtype=dtype
    ).to(device).eval()
    STATE["model"] = model
    # Two tokenizers: the transcript (prompt) uses this repo's tokenizer,
    # while the voice description goes through the text encoder's own
    # tokenizer (google/flan-t5-large; only its small tokenizer files are
    # fetched on first load, then cached).
    STATE["prompt_tok"] = AutoTokenizer.from_pretrained(req["model_dir"])
    desc_name = getattr(model.config.text_encoder, "_name_or_path", "") or "google/flan-t5-large"
    STATE["desc_tok"] = AutoTokenizer.from_pretrained(desc_name)
    STATE["device"] = device
    return {"device": device}


def unload(req=None, emit=None):
    STATE["model"] = None
    STATE["prompt_tok"] = None
    STATE["desc_tok"] = None
    common.free_memory()
    return {}


def set_voice(req, emit):
    voice = req.get("voice") or {}
    STATE["speaker"] = voice.get("speaker") or "Arjun"
    STATE["instruct"] = (voice.get("instruct") or "").strip()
    return {"speaker": STATE["speaker"]}


def synth(req, emit):
    import numpy as np
    import soundfile as sf
    import torch

    model, device = STATE["model"], STATE["device"]
    sr = int(model.audio_encoder.config.sampling_rate)
    description = STATE["instruct"] or DEFAULT_DESCRIPTION.format(speaker=STATE["speaker"])
    desc = STATE["desc_tok"](description, return_tensors="pt").to(device)
    pieces = []
    for chunk in _chunks(req["text"]):
        prompt = STATE["prompt_tok"](chunk, return_tensors="pt").to(device)
        with torch.no_grad():
            generation = model.generate(
                input_ids=desc.input_ids,
                attention_mask=desc.attention_mask,
                prompt_input_ids=prompt.input_ids,
                prompt_attention_mask=prompt.attention_mask,
            )
        pieces.append(common.to_numpy(generation))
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
