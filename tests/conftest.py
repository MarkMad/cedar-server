"""Every test runs the real app against a throwaway data directory, with the
voice engine replaced by a stub so no Kokoro is needed."""
from __future__ import annotations

import base64
import os
import sys
import tempfile
from pathlib import Path

import pytest

_TMP = tempfile.mkdtemp(prefix="cedar-test-")
os.environ["CEDAR_DATA"] = _TMP
os.environ["CEDAR_KEY"] = "test-owner-key-0123456"
os.environ["CEDAR_TTS_KEY"] = "test-tts-key-0123456789"
os.environ["CEDAR_KOKORO_URL"] = "http://kokoro.invalid:8880"
os.environ["CEDAR_TTS_LOOKAHEAD"] = "0"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from cedar import tts  # noqa: E402
from cedar.main import app  # noqa: E402

KEY = os.environ["CEDAR_KEY"]
AUTH = {"Authorization": f"Bearer {KEY}"}
TTS_AUTH = {"Authorization": f"Bearer {os.environ['CEDAR_TTS_KEY']}"}


async def _fake_synthesize(text: str, voice: str, speed: float = 1.0, timing: bool = False,
                           store: bool = True) -> dict:
    words = text.split()
    step = 0.3
    extra = {"timing": {"cached": False, "rtf": 0.1}} if timing else {}
    return {
        **extra,
        "format": "mp3",
        "audio_b64": base64.b64encode(b"\xff\xfb\x90\x00" + b"\0" * 64).decode(),
        "words": [{"start": i * step, "end": i * step + 0.25, "cs": -1, "ce": -1}
                  for i in range(len(words))],
        "duration": len(words) * step,
    }


async def _fake_health() -> bool:
    return True


async def _fake_list_voices() -> list[str]:
    return ["af_heart", "af_aoede", "af_bella", "bf_lily", "am_michael", "bm_george",
            "ef_dora", "ff_siwis"]


@pytest.fixture(scope="session")
def client():
    tts.synthesize = _fake_synthesize
    tts.health = _fake_health
    tts.list_voices = _fake_list_voices
    with TestClient(app) as c:
        yield c
