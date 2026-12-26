"""OmniVoice: the engine choice, what it is sent, its cache identity, and Tagalog."""
from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from cedar import lang, substitute, tts
from cedar.routes import system
from conftest import AUTH

_synthesize = tts.synthesize
_synthesize_raw = tts.synthesize_raw
_list_voices = tts.list_voices

TAGALOG = (
    "Nakaparada ang kotse sa harap ng bahay mula pa noong madaling araw at walang nakakaalam kung "
    "kanino ito. Pinag-usapan ito ng mga kapitbahay noong gabi, ngunit hindi nila inamin na may "
    "nakita sila. Nang tumaas ang araw, lumabas ang isang lalaki at sinabi niya na kilala niya ang kotse.")


@pytest.fixture
def omnivoice(monkeypatch, tmp_path):
    """A server with OmniVoice configured; returns the requests the engine got."""
    for name in ("LANG_LABEL", "_SPEAKS", "_DEFAULT", "_WORDS"):
        monkeypatch.setattr(lang, name, dict(getattr(lang, name)))
    lang.enable_tagalog()
    monkeypatch.setattr(tts, "OMNIVOICE_URL", "http://omnivoice.invalid")
    monkeypatch.setattr(tts, "_CACHE", tmp_path)
    monkeypatch.setattr(tts, "_encode", lambda source: tts._SILENCE_MP3 if source == b"RIFFwav" else None)
    sent = []

    def handler(request):
        sent.append((request.url.path, json.loads(request.content) if request.content else None))
        if request.url.path == "/voices":
            return httpx.Response(200, json={"voices": ["af_omni_ava", "tf_omni_maya", "../bad"]})
        return httpx.Response(200, content=b"RIFFwav")

    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient
    monkeypatch.setattr(tts, "_new_synthesis_client", lambda: client(transport=transport))
    monkeypatch.setattr(tts.httpx, "AsyncClient", lambda **_: client(transport=transport))
    return sent


def test_tagalog_sentence_is_sent_encoded_highlighted_and_cached(omnivoice):
    text = "Kumusta [ka] na?"
    result = asyncio.run(_synthesize(text, "tf_omni_maya"))
    # Brackets are commands to the engine, so the book's own never reach it.
    assert omnivoice == [("/tts", {"text": "Kumusta (ka) na?", "voice": "tf_omni_maya", "language": "fil"})]
    assert result["format"] == "mp3" and result["duration"] > 0
    assert [text[w["cs"]:w["ce"]] for w in result["words"]] == ["Kumusta", "ka", "na"]
    assert asyncio.run(_synthesize(text, "tf_omni_maya"))["cached"] is True
    assert len(omnivoice) == 1


def test_raw_audio_uses_the_engine_too(omnivoice):
    assert asyncio.run(_synthesize_raw("Hello.", "af_omni_ava")) == b"RIFFwav"
    assert omnivoice[0][1]["language"] == "en"


def test_voice_without_the_engine_fails_and_never_reaches_kokoro(monkeypatch):
    asked = []

    async def ask(*args):
        asked.append(args)

    monkeypatch.setattr(tts, "_ask_kokoro", ask)
    for speak in (_synthesize, _synthesize_raw):
        with pytest.raises(RuntimeError, match="OmniVoice is not configured"):
            asyncio.run(speak("Never cached here.", "af_omni_ava"))
    assert not asked


def test_picker_lists_only_well_formed_engine_voices(omnivoice, monkeypatch):
    monkeypatch.setattr(tts, "POCKET_URL", "")
    voices = asyncio.run(_list_voices())
    assert "tf_omni_maya" in voices and "../bad" not in voices


def test_cache_key_names_the_engine(monkeypatch):
    text, voice = "Hello there", "af_omni_ava"
    kokoro = tts._key(text, "af_heart")
    keys = {tts._key(text, voice)}
    monkeypatch.setattr(tts, "OMNIVOICE_STEPS", 16)
    keys.add(tts._key(text, voice))
    monkeypatch.setattr(tts, "OMNIVOICE_VERSION", "9.9.9")
    keys.add(tts._key(text, voice))
    assert len(keys) == 3
    assert tts._key(text, "af_heart") == kokoro


def test_rules_can_be_scoped_to_omnivoice():
    rules = {"en": {"omnivoice": {"Cedar": "See-dar"}}}
    assert substitute.validate(rules) == rules
    assert tts.engine_of("af_omni_ava") == "omnivoice"
    assert tts.engine_of("af_pocket_alba") == "pocket"
    assert tts.engine_of("af_heart") == "kokoro"


def test_tagalog_is_detected_and_read_by_a_tagalog_voice(omnivoice):
    assert lang.detect(TAGALOG) == "tl"
    assert lang.resolve("tl", {}, "af_heart") == "tf_omni_maya"
    assert lang.resolve("tl", {"tl": "tm_omni_andres"}, "af_heart") == "tm_omni_andres"
    assert lang.resolve("en", {}, "tf_omni_maya") == lang.default_voice("en")


def test_tagalog_changes_nothing_without_the_engine():
    assert "tl" not in lang.LANG_LABEL
    assert lang.detect(TAGALOG) is None
    assert lang.resolve(None, {}, "af_heart") == "af_heart"


def test_rule_preview_picks_a_voice_of_the_asked_engine(client, omnivoice):
    assert system._preview_voice("tl", "omnivoice") == "tf_omni_maya"
    assert system._preview_voice("en", "omnivoice") == "af_omni_ava"
    assert tts.engine_of(system._preview_voice("tl", "kokoro")) == "kokoro"


def test_a_tagalog_import_gets_the_tagalog_voice(client, omnivoice):
    made = client.post("/api/documents/from_text", headers=AUTH, json={"text": TAGALOG}).json()
    doc = client.get(f"/api/documents/{made['id']}", headers=AUTH).json()
    assert (doc["lang"], doc["voice"]) == ("tl", "tf_omni_maya")
    assert client.get("/api/voices", headers=AUTH).json()["languages"]["tl"] == "Tagalog"
