"""WAV conversion fallback when FFmpeg is missing (voice cloning import)."""
import sys
import tempfile
import types
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# processing imports numpy/soundfile; stub soundfile if absent, numpy is needed.
try:
    import soundfile  # noqa: F401
except ImportError:
    sf = types.ModuleType("soundfile")
    sf.info = lambda p: (_ for _ in ()).throw(RuntimeError("no soundfile"))
    sf.read = sf.write = lambda *a, **k: None
    sys.modules["soundfile"] = sf

import numpy as np

import audio.processing as proc


def make_wav(path, sr=44100, channels=2, seconds=0.5):
    t = np.linspace(0, seconds, int(sr * seconds), endpoint=False)
    tone = (np.sin(2 * np.pi * 440 * t) * 16000).astype("<i2")
    frames = np.repeat(tone[:, None], channels, axis=1).tobytes()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(frames)


def main():
    # Force the no-FFmpeg path.
    proc.run_ffmpeg = lambda args: (_ for _ in ()).throw(proc.AudioError("FFmpeg was not found"))
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / "voice.wav", Path(tmp) / "reference.wav"
        make_wav(src)
        proc.convert_to_wav(str(src), str(dst), sample_rate=24000, mono=True)
        with wave.open(str(dst), "rb") as w:
            assert w.getnchannels() == 1 and w.getframerate() == 24000 and w.getsampwidth() == 2
            assert abs(w.getnframes() - 12000) <= 2, w.getnframes()
        assert abs(proc.duration_of(str(dst)) - 0.5) < 0.01
        # Non-WAV without FFmpeg: clear, actionable error.
        mp3 = Path(tmp) / "voice.mp3"
        mp3.write_bytes(b"not audio")
        try:
            proc.convert_to_wav(str(mp3), str(dst), sample_rate=24000, mono=True)
            raise AssertionError("mp3 without ffmpeg should fail")
        except proc.AudioError as e:
            assert "WAV" in str(e), e
    print("WAV FALLBACK OK")


if __name__ == "__main__":
    main()
