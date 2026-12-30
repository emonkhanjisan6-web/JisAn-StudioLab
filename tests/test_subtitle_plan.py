"""Subtitle model not ready must never block voice generation."""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# pipeline.generator imports audio/system helpers that need optional deps
# (soundfile/psutil) not present in every test environment; the pure helper
# under test does not use them.
for _name in ("soundfile", "psutil", "imageio_ffmpeg"):
    sys.modules.setdefault(_name, types.ModuleType(_name))

from pipeline.generator import subtitle_plan

# Not requested -> no subtitles, no warning.
assert subtitle_plan(False, "aligned", "Whisper BN", False) == (False, None)
# Requested + ready -> run.
assert subtitle_plan(True, "aligned", "Whisper BN", True) == (True, None)
assert subtitle_plan(True, "asr", "Whisper BN", True) == (True, None)
# Requested + not ready -> skip with bilingual warning (voice still runs).
run, warn = subtitle_plan(True, "aligned", "Whisper Large-v3-Turbo-BN", False)
assert run is False and "Whisper Large-v3-Turbo-BN" in warn and "সাবটাইটেল" in warn
assert "voiceover will still be created" in warn
# Requested + no model selected -> skip with warning.
run, warn = subtitle_plan(True, "aligned", "", False)
assert run is False and warn
# Script timing needs no recognition model -> always runs.
assert subtitle_plan(True, "script", "Whisper BN", False) == (True, None)
assert subtitle_plan(True, "script", "", False) == (True, None)

print("SUBTITLE PLAN OK")
