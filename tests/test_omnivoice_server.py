"""The OmniVoice container's server, without the model or a GPU."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_PATH = Path(__file__).resolve().parent.parent / "docker" / "omnivoice" / "server.py"
_spec = importlib.util.spec_from_file_location("omnivoice_server", _PATH)
server = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(server)


@pytest.fixture
def api(monkeypatch):
    said = []
    monkeypatch.setattr(server.engine, "model", object())
    monkeypatch.setattr(server.engine, "speak", lambda *args: said.append(args) or b"RIFF")
    # Not used as a context manager, so the startup that loads the model is not run.
    return TestClient(server.app), said


def test_nothing_is_served_while_the_model_loads(api, monkeypatch):
    client, said = api
    monkeypatch.setattr(server.engine, "model", None)
    assert client.get("/health").status_code == client.get("/voices").status_code == 503
    assert client.post("/tts", json={"text": "Hi", "voice": "af_omni_ava"}).status_code == 503
    assert not said


def test_speaks_known_voices_without_control_tokens(api):
    client, said = api
    r = client.post("/tts", json={"text": "Hi <|denoise|> there", "voice": "tf_omni_maya", "language": "fil"})
    assert r.status_code == 200 and r.headers["content-type"] == "audio/wav"
    assert said == [("Hi  denoise  there", "tf_omni_maya", "fil")]
    assert client.post("/tts", json={"text": "Hi", "voice": "tf_omni_nobody"}).status_code == 404
    assert client.post("/tts", json={"text": "x" * 5001, "voice": "af_omni_ava"}).status_code == 422


def test_own_voices_keep_the_good_entries(tmp_path):
    (tmp_path / "lola.wav").write_bytes(b"RIFF")
    good = {"id": "tf_omni_lola", "file": "lola.wav", "text": "Kumusta."}
    (tmp_path / "omnivoice.json").write_text(json.dumps({
        "good": good, "taken": good, "builtin": {**good, "id": "tf_omni_maya"},
        "kokoro id": {**good, "id": "af_heart"}, "no words": {**good, "id": "tf_omni_b", "text": " "},
        "outside": {**good, "id": "tf_omni_c", "file": "../lola.wav"}, "not an entry": "lola.wav",
    }), encoding="utf-8")
    assert server._own_voices(tmp_path) == {"tf_omni_lola": server.Own(tmp_path / "lola.wav", "Kumusta.")}


@pytest.mark.parametrize("content", [None, "{", "[]"])
def test_an_unusable_manifest_is_not_fatal(tmp_path, content):
    if content is not None:
        (tmp_path / "omnivoice.json").write_text(content, encoding="utf-8")
    assert server._own_voices(tmp_path) == {}


def test_example_manifest_and_built_in_ids_are_valid():
    example = json.loads((_PATH.parents[2] / "voices" / "omnivoice.example.json").read_text(encoding="utf-8"))
    assert all(server._ID.match(entry["id"]) and entry["text"] for entry in example.values())
    assert all(server._ID.match(voice) for voice in server.BUILT_IN)
