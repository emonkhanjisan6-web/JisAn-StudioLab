"""User-added custom models (Hugging Face repo or local folder).

Custom entries are saved as JSON in the data root (``custom_models.json``,
next to the Models/Envs folders, so updates never overwrite them) and merged
into the built-in catalog at load. Each custom model must match one of the
generic worker types below — arbitrary model code is never run.
"""
import json
import re
import shutil
from pathlib import Path

from model_manager.downloader import write_manifest

CUSTOM_FILE_NAME = "custom_models.json"

# Generic, already-supported model types a custom model can use.
CUSTOM_TYPES = {
    "mms": {
        "label": "MMS / VITS voice (transformers) — e.g. facebook/mms-tts-ben",
        "kind": "tts",
        "worker": "mms_worker.py",
        "python": "3.12",
        "torch": True,
        "packages": ["transformers", "torch", "soundfile", "sentencepiece"],
        "allow_patterns": [
            "config.json", "model.safetensors", "pytorch_model.bin",
            "tokenizer*", "vocab.json", "special_tokens_map.json",
            "generation_config.json",
        ],
        "ignore_patterns": [".gitattributes", "*.md"],
        "dependencies": "transformers, PyTorch",
        "vram_gb": 1.0,
        "ram_gb": 2,
    },
    "piper": {
        "label": "Piper voice (ONNX, CPU) — e.g. a piper-voices voice folder",
        "kind": "tts",
        "worker": "piper_worker.py",
        "python": "3.12",
        "torch": False,
        "packages": ["piper-tts", "soundfile"],
        "allow_patterns": ["*.onnx", "*.onnx.json", "MODEL_CARD"],
        "ignore_patterns": [".gitattributes"],
        "dependencies": "piper-tts (ONNX, CPU)",
        "vram_gb": 0.0,
        "ram_gb": 1,
    },
    "faster_whisper": {
        "label": "Whisper subtitles (faster-whisper / CTranslate2)",
        "kind": "asr",
        "worker": "faster_whisper_worker.py",
        "python": "3.12",
        "torch": False,
        "packages": ["faster-whisper", "soundfile", "nvidia-cublas-cu12", "nvidia-cudnn-cu12"],
        "allow_patterns": [],
        "ignore_patterns": [".gitattributes", "*.md"],
        "dependencies": "faster-whisper",
        "vram_gb": 2.0,
        "ram_gb": 4,
    },
}

_REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,95}/[A-Za-z0-9][A-Za-z0-9._-]{0,95}$")


class CustomModelError(Exception):
    pass


def custom_file(settings):
    return Path(settings.root) / CUSTOM_FILE_NAME


def validate_repo_id(repo):
    repo = (repo or "").strip().strip("/")
    # Accept a pasted Hugging Face URL too.
    for prefix in ("https://huggingface.co/", "http://huggingface.co/", "huggingface.co/"):
        if repo.lower().startswith(prefix):
            repo = repo[len(prefix):]
            break
    repo = repo.split("/tree/")[0].split("/resolve/")[0].strip("/")
    if not _REPO_RE.match(repo):
        raise CustomModelError(
            "Hugging Face repo ID thik na / invalid repo ID. Example: facebook/mms-tts-ben "
            "(owner/model-name, no spaces)."
        )
    return repo


def slugify(text):
    slug = re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")
    return slug or "model"


def build_entry(name, type_key, language, repo="", license_text=""):
    """Catalog entry dict for a custom model. Raises CustomModelError."""
    if type_key not in CUSTOM_TYPES:
        raise CustomModelError(f"Unknown model type: {type_key}")
    name = (name or "").strip()
    if not name:
        raise CustomModelError("Model er ekta name dao / give the model a name.")
    if language not in ("bn", "en"):
        raise CustomModelError("Language must be Bangla (bn) or English (en).")
    t = CUSTOM_TYPES[type_key]
    repo = validate_repo_id(repo) if repo else ""
    base = repo.split("/")[-1] if repo else name
    return {
        "id": "custom_" + slugify(base),
        "name": name,
        "kind": t["kind"],
        "languages": [language],
        "repo": repo,
        "revision": "main",
        "allow_patterns": list(t["allow_patterns"]),
        "ignore_patterns": list(t["ignore_patterns"]),
        "description": f"Custom model added by you ({t['label'].split(' — ')[0]}).",
        "license": (license_text or "").strip() or "Check the model card before commercial use",
        "approx_size_gb": 0.0,
        "vram_gb": t["vram_gb"],
        "ram_gb": t["ram_gb"],
        "dependencies": t["dependencies"],
        "python": t["python"],
        "torch": t["torch"],
        "packages": list(t["packages"]),
        "no_deps_packages": [],
        "requirements_file": "",
        "worker": t["worker"],
        "supports_cloning": False,
        "needs_reference": False,
        "default_voice": "",
        "params": [],
        "notes": "Custom model. Only works if the repo really is this model type. "
                 "Check its license on the model page; gated models cannot download.",
        "custom": True,
        "custom_type": type_key,
    }


def load_custom_entries(path):
    p = Path(path)
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return []
    entries = data.get("models", []) if isinstance(data, dict) else data
    return [e for e in entries if isinstance(e, dict) and e.get("id")]


def save_custom_entries(path, entries):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"models": entries}, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)


def add_custom_entry(settings, catalog, entry):
    """Validate + persist a custom entry. Returns the entry."""
    if entry["id"] in catalog:
        raise CustomModelError(
            f"'{entry['name']}' already exists in the library (id: {entry['id']}). "
            "Use a different name/repo."
        )
    path = custom_file(settings)
    entries = load_custom_entries(path)
    if any(e["id"] == entry["id"] for e in entries):
        raise CustomModelError(f"'{entry['name']}' was already added as a custom model.")
    entries.append(entry)
    save_custom_entries(path, entries)
    return entry


def remove_custom_entry(settings, model_id):
    path = custom_file(settings)
    entries = [e for e in load_custom_entries(path) if e["id"] != model_id]
    save_custom_entries(path, entries)


def import_local_folder(settings, entry, source_dir):
    """Copy a downloaded model folder into Models/<id> and mark files complete.

    After this, the normal Install & Verify button installs the environment
    and verifies — no download happens because the manifest is complete.
    """
    src = Path(source_dir)
    if not src.is_dir():
        raise CustomModelError(f"Folder not found: {src}")
    files = [p for p in src.rglob("*") if p.is_file() and p.name not in ("install.json", "ready.json")]
    if not files:
        raise CustomModelError("That folder is empty — pick the folder containing the model files.")
    dest = Path(settings.models_dir) / entry["id"]
    if dest.exists() and any(dest.iterdir()):
        raise CustomModelError(f"Model folder already exists: {dest}. Delete the old model first.")
    dest.mkdir(parents=True, exist_ok=True)
    manifest_files = {}
    for p in files:
        rel = p.relative_to(src)
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, target)
        manifest_files[rel.as_posix()] = {"size": target.stat().st_size, "sha256": None, "verified": True}
    write_manifest(dest, {
        "repo": entry.get("repo") or f"local:{src.name}",
        "revision": "local",
        "complete": True,
        "files": manifest_files,
    })
    return dest
