import os
import subprocess
import wave
from pathlib import Path

import numpy as np
import soundfile as sf

from system.sysinfo import ffmpeg_path


class AudioError(Exception):
    pass


def _flags():
    return subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def run_ffmpeg(args):
    exe = ffmpeg_path()
    if not exe:
        raise AudioError("FFmpeg was not found. Reinstall the app, or use a WAV file (WAV works without FFmpeg).")
    r = subprocess.run([exe, "-y", "-hide_banner", "-loglevel", "error"] + [str(a) for a in args], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=_flags())
    if r.returncode != 0:
        raise AudioError("FFmpeg failed: " + r.stderr.strip()[-500:])


def _convert_wav_fallback(src, dst, sample_rate=None, mono=True):
    """Pure-Python WAV conversion used when FFmpeg is unavailable.

    Handles PCM WAV (8/16/24/32-bit), downmixes to mono and resamples by
    linear interpolation. Raises AudioError for anything else.
    """
    try:
        with wave.open(str(src), "rb") as w:
            channels, width, rate, frames = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
            raw = w.readframes(frames)
    except Exception as e:
        raise AudioError(f"Could not read this WAV file ({e}). Please use a standard WAV recording.") from e
    if width == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif width == 2:
        data = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        data = ((b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)) << 8 >> 8).astype(np.float32) / 8388608.0
        channels_data = data
        data = channels_data
    elif width == 4:
        data = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    else:
        raise AudioError("Unsupported WAV format. Please use a standard 16-bit WAV recording.")
    if channels > 1:
        data = data[: len(data) // channels * channels].reshape(-1, channels)
        data = data.mean(axis=1) if mono else data[:, 0]
    target = int(sample_rate or rate)
    if target != rate and data.size:
        n = max(1, int(round(data.size * target / rate)))
        data = np.interp(np.linspace(0, data.size - 1, n), np.arange(data.size), data).astype(np.float32)
    pcm = np.clip(data, -1.0, 1.0)
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(target)
        w.writeframes((pcm * 32767).astype("<i2").tobytes())


def convert_to_wav(src, dst, sample_rate=None, mono=True):
    args = ["-i", src]
    if mono:
        args += ["-ac", "1"]
    if sample_rate:
        args += ["-ar", sample_rate]
    args += ["-c:a", "pcm_s16le", dst]
    try:
        run_ffmpeg(args)
    except AudioError:
        if Path(src).suffix.lower() == ".wav":
            _convert_wav_fallback(src, dst, sample_rate=sample_rate, mono=mono)
            return
        raise AudioError(
            "FFmpeg is not available, so this file format cannot be converted. "
            "Please add the voice as a WAV file instead (WAV always works), "
            "or reinstall the app / install FFmpeg and try again."
        )


def convert_for_asr(src, dst):
    convert_to_wav(src, dst, sample_rate=16000, mono=True)


def change_speed(src, dst, speed):
    if abs(speed - 1.0) < 0.01:
        if os.fspath(src) != os.fspath(dst):
            Path(dst).write_bytes(Path(src).read_bytes())
        return
    filters = []
    s = speed
    while s > 2.0:
        filters.append("atempo=2.0")
        s /= 2.0
    while s < 0.5:
        filters.append("atempo=0.5")
        s /= 0.5
    filters.append(f"atempo={s:.4f}")
    run_ffmpeg(["-i", src, "-filter:a", ",".join(filters), "-c:a", "pcm_s16le", dst])


def export_mp3(src, dst, bitrate="192k"):
    run_ffmpeg(["-i", src, "-codec:a", "libmp3lame", "-b:a", bitrate, dst])


def resample_wav(src, dst, sample_rate):
    run_ffmpeg(["-i", src, "-ar", sample_rate, "-c:a", "pcm_s16le", dst])


def read_mono(path):
    data, sr = sf.read(path, dtype="float32", always_2d=False)
    if data.ndim > 1:
        data = data.mean(axis=1)
    return data, sr


def trim_silence(audio, sr, threshold_db=-50.0, keep_ms=80):
    if audio.size == 0:
        return audio
    thr = 10 ** (threshold_db / 20.0)
    idx = np.where(np.abs(audio) > thr)[0]
    if idx.size == 0:
        return audio
    keep = int(sr * keep_ms / 1000)
    start = max(int(idx[0]) - keep, 0)
    end = min(int(idx[-1]) + keep, audio.size)
    return audio[start:end]


def silence(sr, ms):
    return np.zeros(int(sr * ms / 1000.0), dtype="float32")


def concat_audio(parts, sr, gap_ms):
    out = []
    for i, p in enumerate(parts):
        if i > 0 and gap_ms > 0:
            out.append(silence(sr, gap_ms))
        out.append(p)
    return np.concatenate(out) if out else np.zeros(0, dtype="float32")


def duration_of(path):
    try:
        info = sf.info(path)
        return info.frames / float(info.samplerate)
    except Exception:
        with wave.open(str(path), "rb") as w:
            return w.getnframes() / float(w.getframerate())


def write_wav(path, audio, sr):
    sf.write(path, audio, sr, subtype="PCM_16")
