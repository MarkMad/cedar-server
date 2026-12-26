"""A small HTTP server around the OmniVoice library, for Cedar only.

    GET  /health  -> 200 once the model is loaded, 503 before
    GET  /voices  -> {"voices": [ids]}
    POST /tts     -> {"text", "voice", "language"} in, a 24 kHz mono PCM16 WAV out

OmniVoice has no fixed speakers. It clones a recording, or invents a voice from a
description, a slightly different one each time, which would change the narrator
between sentences. So each built-in voice below is invented once, from a fixed
seed, kept in the state volume, and cloned for every sentence after that. The
owner's own recordings are cloned the same way (see _own_voices).
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import re
import threading
import wave
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, NamedTuple

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

log = logging.getLogger("uvicorn.error")

MODEL = os.environ.get("OMNIVOICE_MODEL", "k2-fsa/OmniVoice")
REVISION = os.environ.get("OMNIVOICE_REVISION") or None
STEPS = int(os.environ.get("CEDAR_OMNIVOICE_STEPS") or "32")
STATE_DIR = Path(os.environ.get("OMNIVOICE_STATE", "/state"))
VOICES_DIR = Path(os.environ.get("OMNIVOICE_VOICES", "/voices"))
MANIFEST = "omnivoice.json"
SAMPLE_RATE = 24_000
SEED = 7

_ID = re.compile(r"^[a-z][fm]_omni_[a-z0-9_]+$")
_FILE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.wav$")


class Design(NamedTuple):
    language: str
    instruct: str
    text: str


_ENGLISH = ("Good morning. I will be reading your books and articles today, "
            "and I hope you enjoy the sound of my voice.")
_TAGALOG = ("Magandang umaga po. Ako ang magbabasa ng inyong mga aklat, "
            "at sana ay magustuhan ninyo ang aking boses.")
BUILT_IN: dict[str, Design] = {
    "af_omni_ava": Design("en", "female, young adult, moderate pitch, american accent", _ENGLISH),
    "am_omni_noah": Design("en", "male, middle-aged, low pitch, american accent", _ENGLISH),
    "tf_omni_maya": Design("fil", "female, young adult, moderate pitch", _TAGALOG),
    "tm_omni_andres": Design("fil", "male, middle-aged, low pitch", _TAGALOG),
}


class Own(NamedTuple):
    path: Path
    text: str


def _own_voices(folder: Path) -> dict[str, Own]:
    """The owner's recordings: {"name": {"id": ..., "file": ..., "text": ...}} in
    omnivoice.json, `text` being what the recording says. A bad entry is skipped
    with a warning, so it does not cost the owner the voices that work."""
    try:
        manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        log.warning("own voices: cannot use %s (%s)", MANIFEST, exc)
        return {}
    if not isinstance(manifest, dict):
        log.warning("own voices: %s must be an object", MANIFEST)
        return {}
    out: dict[str, Own] = {}
    for name, entry in manifest.items():
        entry = entry if isinstance(entry, dict) else {}
        voice, file, text = entry.get("id"), entry.get("file"), entry.get("text")
        if not isinstance(voice, str) or not _ID.match(voice) or voice in BUILT_IN or voice in out:
            log.warning("own voices: %r needs an unused id like tf_omni_name (got %r)", name, voice)
        elif not isinstance(file, str) or not _FILE.match(file) or not (folder / file).is_file():
            log.warning("own voices: %r has no usable .wav file (%r)", name, file)
        elif not isinstance(text, str) or not text.strip():
            log.warning("own voices: %r needs \"text\", the words the recording says", name)
        else:
            out[voice] = Own(folder / file, text.strip())
    return out


class Engine:
    def __init__(self) -> None:
        self.model: Any = None
        self.own = _own_voices(VOICES_DIR)
        self._prompts: dict[str, Any] = {}
        # One GPU, one model: Cedar decides how many sentences it asks for at once.
        self._lock = threading.Lock()

    def load(self) -> None:
        import torch
        from huggingface_hub import snapshot_download
        from omnivoice import OmniVoice

        cuda = torch.cuda.is_available()
        if not cuda:
            log.warning("no NVIDIA GPU is visible: speech will be slower than real time")
        path = MODEL if Path(MODEL).is_dir() else snapshot_download(MODEL, revision=REVISION)
        self.model = OmniVoice.from_pretrained(
            path, device_map="cuda:0" if cuda else "cpu",
            dtype=torch.float16 if cuda else torch.float32)
        log.info("omnivoice ready: %s", ", ".join(self.voices()))

    def voices(self) -> list[str]:
        return [*BUILT_IN, *self.own]

    def _generate(self, text: str, language: str | None, **options: Any) -> Any:
        import numpy as np
        import torch

        # Seeded, so a sentence sounds the same whenever it is made again.
        # Not normalize_text=True: it rewords English dates, garbles "1990s", and reads
        # Tagalog numbers in Finnish (its num2words cuts "fil" to "fi").
        torch.manual_seed(SEED)
        return np.asarray(self.model.generate(text=text, language=language, num_step=STEPS, **options)[0])

    def _prompt(self, voice: str) -> Any:
        """The recording `voice` is cloned from, invented on first use if built in."""
        if voice in self._prompts:
            return self._prompts[voice]
        if voice in self.own:
            own = self.own[voice]
            prompt = self.model.create_voice_clone_prompt(ref_audio=str(own.path), ref_text=own.text)
        else:
            prompt = self._designed(voice, BUILT_IN[voice])
        self._prompts[voice] = prompt
        return prompt

    def _designed(self, voice: str, design: Design) -> Any:
        import torch
        from omnivoice import VoiceClonePrompt

        identity = hashlib.sha256(repr((MODEL, REVISION, STEPS, SEED, design)).encode()).hexdigest()[:12]
        saved = STATE_DIR / f"{voice}-{identity}.pt"
        try:
            return VoiceClonePrompt.load(str(saved))
        except FileNotFoundError:
            pass
        except Exception as exc:
            log.warning("%s: saved voice is unreadable, making it again (%s)", voice, exc)
        audio = self._generate(design.text, design.language, instruct=design.instruct)
        prompt = self.model.create_voice_clone_prompt(
            ref_audio=(torch.from_numpy(audio), SAMPLE_RATE), ref_text=design.text)
        part = saved.with_suffix(".part")
        prompt.save(str(part))
        os.replace(part, saved)
        return prompt

    def speak(self, text: str, voice: str, language: str | None) -> bytes:
        with self._lock:
            audio = self._generate(text, language, voice_clone_prompt=self._prompt(voice))
        return wav(audio)


def wav(audio: Any) -> bytes:
    """`audio`, a float array, as a mono PCM16 file."""
    pcm = (audio.clip(-1.0, 1.0) * 32767).astype("<i2").tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(SAMPLE_RATE)
        out.writeframes(pcm)
    return buf.getvalue()


engine = Engine()


def _load() -> None:
    try:
        engine.load()
    except Exception:
        # Exit, so Docker restarts the container instead of leaving it at 503.
        log.exception("could not load OmniVoice")
        os._exit(1)


@asynccontextmanager
async def _lifespan(app: FastAPI):
    # In the background: a first start downloads about 3 GB, and /health answers
    # meanwhile.
    threading.Thread(target=_load, daemon=True).start()
    yield


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=_lifespan)


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    voice: str
    language: str | None = Field(default=None, max_length=8)


def _ready() -> None:
    if engine.model is None:
        raise HTTPException(503, "The model is still loading.")


@app.get("/health")
def health():
    _ready()
    return {"ok": True}


@app.get("/voices")
def voices():
    _ready()
    return {"voices": engine.voices()}


@app.post("/tts")
def speak(body: SpeakIn):
    _ready()
    if body.voice not in engine.voices():
        raise HTTPException(404, "Unknown voice.")
    # "<|...|>" is how the model's own control tokens are written.
    text = body.text.replace("<|", " ").replace("|>", " ").strip()
    if not text:
        raise HTTPException(400, "Nothing to say.")
    return Response(engine.speak(text, body.voice, body.language), media_type="audio/wav")
