import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from model_manager.env_manager import (
    KNOWN_TORCH_INDEXES,
    merged_torch_indexes,
    torch_install_attempts,
)
from system.settings import DEFAULTS


def run():
    # Defaults are the known-good list, newest first.
    assert DEFAULTS["torch_indexes"] == ["cu132", "cu130", "cu128", "cu126"]
    assert KNOWN_TORCH_INDEXES == DEFAULTS["torch_indexes"]

    # A stale list saved by an older version heals automatically:
    # cu132 is tried first even though the saved settings never had it.
    healed = merged_torch_indexes(["cu126", "cu128", "cu124"])
    assert healed[0] == "cu132", healed
    assert healed[:4] == ["cu132", "cu130", "cu128", "cu126"], healed
    # The unknown/legacy extra index is preserved, after the known ones.
    assert healed[4:] == ["cu124"], healed

    # A custom extra index is preserved in relative order, without dupes.
    custom = merged_torch_indexes(["cu121", "cu128", "nightly-cu130", "cu121"])
    assert custom == ["cu132", "cu130", "cu128", "cu126", "cu121", "nightly-cu130"], custom

    # Missing/garbage settings fall back to the known list.
    assert merged_torch_indexes(None) == KNOWN_TORCH_INDEXES
    assert merged_torch_indexes("cu128") == KNOWN_TORCH_INDEXES
    assert merged_torch_indexes([]) == KNOWN_TORCH_INDEXES

    # Exact-version attempts for every index come before any unpinned
    # fallback attempt; specs cover only installed packages, with the
    # +cpu local version suffix cleaned off.
    versions = {"torch": "2.16.0+cpu", "torchaudio": "2.16.0+cpu"}
    attempts = torch_install_attempts(versions, healed)
    assert len(attempts) == 2 * len(healed), attempts
    exact, fallback = attempts[: len(healed)], attempts[len(healed):]
    assert [a[0] for a in exact] == healed
    assert [a[0] for a in fallback] == healed
    assert all(a[3] for a in exact) and not any(a[3] for a in fallback)
    for _, specs, reinstall, _ in exact:
        assert specs == ["torch==2.16.0", "torchaudio==2.16.0"], specs
        assert reinstall == [
            "--reinstall-package", "torch",
            "--reinstall-package", "torchaudio",
        ], reinstall
    for _, specs, reinstall, _ in fallback:
        assert specs == ["torch", "torchaudio"], specs
        assert "--reinstall-package" in reinstall

    # torchvision is included only when installed, in canonical order
    # regardless of the input dict order.
    versions = {"torchvision": "0.31.0+cpu", "torch": "2.16.0+cpu"}
    attempts = torch_install_attempts(versions, ["cu132"])
    assert attempts[0][1] == ["torch==2.16.0", "torchvision==0.31.0"], attempts
    assert attempts[1][1] == ["torch", "torchvision"], attempts

    print("TORCH INDEXES OK", healed)


if __name__ == "__main__":
    run()
