"""Word substitutions: the rules, the offsets they move, and the knob that holds them."""
from __future__ import annotations

import asyncio
import json
import struct

import httpx
import pytest

from cedar import settings, substitute, tts
from conftest import AUTH

# The session's API fixture replaces tts.synthesize for the rest of the run,
# so the real one is kept here.
_synthesize = tts.synthesize


@pytest.fixture(autouse=True)
def clean_rules():
    """The rules live in the one server database, so they are cleared either
    side of every test here."""
    settings.init_tables()
    settings.put("substitutions", {})
    yield
    settings.put("substitutions", {})


def _wav(pcm=b"\x01\x00" * 6000):
    fmt = struct.pack("<HHIIHH", 1, 1, 24000, 48000, 2, 16)
    size = len(pcm)
    return (b"RIFF" + struct.pack("<I", size + 36) + b"WAVEfmt " + struct.pack("<I", len(fmt))
            + fmt + b"data" + struct.pack("<I", size) + pcm)


def _said(rules):
    """The replacement each word gets, without the flags that travel with it."""
    return {word: rule.to for word, rule in rules.items()}


# ------------------------------------------------------------------ validation

def test_validate_accepts_a_language_map_and_normalises_it():
    out = substitute.validate({"EN": {"Kokoro": "Koh-KOH-roh"}, "*": {"Mr.": "Mister"}})
    # The flat form means "every engine"; the canonical form says so.
    assert out == {"en": {"*": {"Kokoro": "Koh-KOH-roh"}}, "*": {"*": {"Mr.": "Mister"}}}


def test_validate_accepts_engine_scoped_rules_mixed_with_flat_ones():
    out = substitute.validate({"en": {"cat": "dog", "Pocket": {"Kokoro": "Ko-ko-ro"},
                                      "kokoro": {"Kokoro": "Koh-KOH-roh"}}})
    assert out == {"en": {"*": {"cat": "dog"}, "pocket": {"Kokoro": "Ko-ko-ro"},
                          "kokoro": {"Kokoro": "Koh-KOH-roh"}}}


@pytest.mark.parametrize("bad", [
    {"en": {"piper": {"a": "b"}}},          # not an engine
    {"en": {"pocket": {"a": ""}}},          # nothing to say instead
    {"en": {"pocket": {"...": "x"}}},       # no letters in the word
    {"en": {"pocket": {"a": 3}}},           # a replacement that is not a string
])
def test_validate_refuses_bad_engine_rules(bad):
    with pytest.raises(substitute.RulesError):
        substitute.validate(bad)


def test_validate_caps_count_the_rules_across_engines():
    with pytest.raises(substitute.RulesError):
        substitute.validate({"en": {"kokoro": {f"w{i}": "x" for i in range(120)},
                                    "pocket": {f"v{i}": "x" for i in range(120)}}})


def test_validate_keeps_a_case_matching_rule_and_stores_a_plain_one_as_a_string():
    out = substitute.validate({"en": {"US": {"to": "United States", "case": True},
                                      "Ave.": {"to": "Avenue", "case": False},
                                      "kokoro": {"Kokoro": {"to": "Koh-KOH-roh", "case": True}}}})
    assert out == {"en": {"*": {"US": {"to": "United States", "case": True}, "Ave.": "Avenue"},
                          "kokoro": {"Kokoro": {"to": "Koh-KOH-roh", "case": True}}}}


def test_a_case_matching_rule_for_a_word_named_like_an_engine_is_a_rule_not_a_bucket():
    out = substitute.validate({"en": {"kokoro": {"to": "Koh-KOH-roh", "case": True}}})
    assert out == {"en": {"*": {"kokoro": {"to": "Koh-KOH-roh", "case": True}}}}
    # Without the flag it is still an engine's table, so a word "to" works there.
    assert substitute.validate({"en": {"kokoro": {"to": "too"}}}) == {"en": {"kokoro": {"to": "too"}}}


@pytest.mark.parametrize("bad", [
    {"en": {"US": {"to": "United States", "case": "yes"}}},        # the flag is not a bool
    {"en": {"US": {"to": "United States", "case": 1}}},
    {"en": {"US": {"case": True}}},                                # nothing to say instead
    {"en": {"US": {"to": "", "case": True}}},
    {"en": {"US": {"to": 3, "case": True}}},
    {"en": {"US": {"to": "United States", "case": True, "extra": 1}}},
    {"en": {"pocket": {"...": {"to": "x", "case": True}}}},        # no letters in the word
])
def test_validate_refuses_a_bad_case_rule(bad):
    with pytest.raises(substitute.RulesError):
        substitute.validate(bad)


def test_validate_caps_count_case_matching_rules():
    with pytest.raises(substitute.RulesError):
        substitute.validate({"en": {f"w{i}": {"to": "x", "case": True} for i in range(201)}})


@pytest.mark.parametrize("bad", [
    {"en": {"": "x"}},                 # an empty word
    {"en": {"a": ""}},                 # nothing to say instead
    {"en": {"a": "b", "c": 3}},        # a replacement that is not a string
    {"eng": {"a": "b"}},               # not a language code
    {"en": "not a table"},
    ["not a map"],
    {"en": {"...": "x"}},              # punctuation with no letters in it
])
def test_validate_refuses_a_map_it_cannot_use(bad):
    with pytest.raises(substitute.RulesError):
        substitute.validate(bad)


def test_validate_caps_a_runaway_map():
    with pytest.raises(substitute.RulesError):
        substitute.validate({"en": {f"word{i}": "x" for i in range(500)}})


# ------------------------------------------------------------------- matching

def test_rules_match_whole_words_only_and_ignore_case():
    spoken, edits = substitute.apply("The Cat sat. Cats and cat.", {"cat": "dog"})
    assert spoken == "The dog sat. Cats and dog."
    # "Cats" is left alone: the rule is for a whole word.
    assert [(e.orig_start, e.orig_end) for e in edits] == [(4, 7), (22, 25)]


def test_the_replacement_is_used_verbatim():
    spoken, _ = substitute.apply("KOKORO and Kokoro", {"kokoro": "Koh-KOH-roh"})
    assert spoken == "Koh-KOH-roh and Koh-KOH-roh"


def test_a_rule_is_not_applied_inside_a_longer_word():
    spoken, edits = substitute.apply("concatenate", {"cat": "dog"})
    assert spoken == "concatenate"
    assert edits == []


def test_a_case_matching_rule_replaces_only_its_own_case():
    rules = {"US": substitute.Rule("United States", True)}
    spoken, edits = substitute.apply("The US and us, US.", rules)
    assert spoken == "The United States and us, United States."
    assert [(e.orig_start, e.orig_end) for e in edits] == [(4, 6), (15, 17)]
    # Compared character for character: no casefolding, not even for ß.
    assert substitute.apply("STRASSE", {"Straße": substitute.Rule("street", True)}) == ("STRASSE", [])
    # Whole words still.
    assert substitute.apply("USA", rules) == ("USA", [])


def test_a_plain_string_rule_still_ignores_case():
    assert substitute.apply("Cat CAT cat", {"Cat": "dog"})[0] == "dog dog dog"
    assert substitute.apply("Cat CAT cat", {"Cat": substitute.Rule("dog")})[0] == "dog dog dog"


def test_a_case_matching_rule_wins_a_tie_within_a_layer():
    rules = {"us": substitute.Rule("we"), "US": substitute.Rule("United States", True)}
    assert substitute.apply("US us Us", rules)[0] == "United States we we"
    # The order the rules are given in does not matter.
    flipped = dict(reversed(list(rules.items())))
    assert substitute.apply("US us Us", flipped)[0] == "United States we we"


def test_the_more_specific_layer_wins_before_case_does():
    settings.put("substitutions", {
        "*": {"US": {"to": "United States", "case": True}},
        "en": {"us": "we"},
    })
    rules = substitute.rules_for(None, "af_heart")
    assert substitute.apply("US us", rules)[0] == "we we"
    # Another language has only the "*" rule.
    assert substitute.apply("US us", substitute.rules_for(None, "ef_dora"))[0] == "United States us"


def test_the_same_word_in_a_more_specific_layer_replaces_the_flag_too():
    settings.put("substitutions", {
        "*": {"US": {"to": "United States", "case": True}},
        "en": {"US": "us"},
    })
    rule = substitute.rules_for(None, "af_heart")["US"]
    assert (rule.to, rule.case) == ("us", False)


def test_a_case_matching_rule_stored_under_an_engine_word_is_read_back():
    # "kokoro" the word, not the engine: a rule object, not a table of rules.
    settings.put("substitutions", {"en": {"kokoro": {"to": "Koh-KOH-roh", "case": True},
                                          "pocket": {"Ave.": "Avenue"}}})
    rules = substitute.rules_for(None, "af_heart", "pocket")
    assert (rules["kokoro"].to, rules["kokoro"].case) == ("Koh-KOH-roh", True)
    assert rules["Ave."].to == "Avenue"
    assert substitute.rules_for(None, "af_heart", "kokoro")["kokoro"].case is True


def test_a_stored_malformed_case_rule_is_dropped_not_fatal():
    settings.put("substitutions", {"en": {"US": {"to": "United States", "case": "yes"},
                                          "ok": "fine"}})
    assert _said(substitute.rules_for(None, "af_heart")) == {"ok": "fine"}


def test_edits_stay_correct_with_case_matching_and_plain_rules_mixed():
    rules = {"US": substitute.Rule("United States", True), "cat": substitute.Rule("dog")}
    original = "US Cat us"
    spoken, edits = substitute.apply(original, rules)
    assert spoken == "United States dog us"
    assert substitute.to_original(edits, 0, 13) == (0, 2)      # "United States" lights "US"
    assert substitute.to_original(edits, 14, 17) == (3, 6)     # "dog" lights "Cat"
    assert substitute.to_original(edits, 18, 20) == (7, 9)     # "us" keeps its own span


def test_the_language_bucket_and_the_any_bucket():
    settings.put("substitutions", {"*": {"a": "A"}, "es": {"b": "B"}})
    # The voice says which language this is; "af_heart" is English, "ef_dora"
    # is Spanish.
    assert _said(substitute.rules_for(None, "ef_dora")) == {"a": "A", "b": "B"}
    assert _said(substitute.rules_for(None, "af_heart")) == {"a": "A"}
    # An explicit language wins over the voice.
    assert _said(substitute.rules_for("es", "af_heart")) == {"a": "A", "b": "B"}


def test_a_new_rule_is_in_force_at_once():
    # The rules are held in memory between sentences, so a change has to be
    # seen the moment it is written rather than whenever the cache happens
    # to be refreshed.
    settings.put("substitutions", {"en": {"cat": "dog"}})
    assert _said(substitute.rules_for(None, "af_heart")) == {"cat": "dog"}
    settings.put("substitutions", {"en": {"cat": "dog", "bird": "plane"}})
    assert _said(substitute.rules_for(None, "af_heart")) == {"cat": "dog", "bird": "plane"}
    settings.put("substitutions", {})
    assert _said(substitute.rules_for(None, "af_heart")) == {}


def test_a_flat_rule_map_from_an_older_server_still_applies():
    # Stored before rules had engines: written straight to the knob, unvalidated.
    settings.put("substitutions", {"en": {"cat": "dog"}, "*": {"Mr.": "Mister"}})
    for engine in (None, "kokoro", "pocket"):
        assert _said(substitute.rules_for(None, "af_heart", engine)) == {"cat": "dog", "Mr.": "Mister"}


def test_an_engine_scoped_rule_applies_to_that_engine_only():
    settings.put("substitutions", {"en": {"pocket": {"Kokoro": "Ko-ko-ro"},
                                          "kokoro": {"Kokoro": "Koh-KOH-roh"}}})
    assert _said(substitute.rules_for(None, "af_heart", "pocket")) == {"Kokoro": "Ko-ko-ro"}
    assert _said(substitute.rules_for(None, "af_heart", "kokoro")) == {"Kokoro": "Koh-KOH-roh"}
    # No engine given: only the rules that hold for every engine.
    assert _said(substitute.rules_for(None, "af_heart")) == {}


def test_the_most_specific_rule_wins():
    settings.put("substitutions", {
        "*": {"*": {"w": "any-any"}, "pocket": {"w": "any-pocket", "x": "x-any-pocket"}},
        "en": {"*": {"w": "en-any", "y": "y-en-any"}, "pocket": {"w": "en-pocket"}},
    })
    assert _said(substitute.rules_for(None, "af_heart", "pocket"))["w"] == "en-pocket"
    # language-any-engine beats "*" + engine ...
    settings.put("substitutions", {
        "*": {"pocket": {"w": "any-pocket"}}, "en": {"*": {"w": "en-any"}}})
    assert _said(substitute.rules_for(None, "af_heart", "pocket"))["w"] == "en-any"
    # ... which beats "*" for every engine.
    settings.put("substitutions", {"*": {"*": {"w": "any-any"}, "pocket": {"w": "any-pocket"}}})
    assert _said(substitute.rules_for(None, "af_heart", "pocket"))["w"] == "any-pocket"
    assert _said(substitute.rules_for(None, "af_heart", "kokoro"))["w"] == "any-any"


def test_a_stored_bad_engine_bucket_is_dropped_not_fatal():
    settings.put("substitutions", {"en": {"piper": {"a": "b"}, "pocket": {"c": 3}, "ok": "fine"}})
    assert _said(substitute.rules_for(None, "af_heart", "pocket")) == {"ok": "fine"}


def test_the_engine_follows_the_voice():
    assert tts.engine_of("af_pocket_alba") == "pocket"
    assert tts.engine_of("af_heart") == "kokoro"
    assert tts.engine_of(None) == "kokoro"


# --------------------------------------------------------------------- offsets

def test_a_span_inside_a_substituted_word_lights_that_word():
    original = "Kokoro is here."
    spoken, edits = substitute.apply(original, {"Kokoro": "Koh-KOH-roh"})
    assert spoken == "Koh-KOH-roh is here."
    # The whole replacement stands for the one word on the screen.
    assert substitute.to_original(edits, 0, 11) == (0, 6)
    # A piece of it stands for the same word.
    assert substitute.to_original(edits, 4, 7) == (0, 6)
    # The words after it move back with it.
    assert substitute.to_original(edits, 12, 14) == (7, 9)
    assert substitute.to_original(edits, 15, 19) == (10, 14)


def test_a_span_with_no_edits_is_left_alone():
    assert substitute.to_original([], 3, 8) == (3, 8)


def test_a_rule_for_another_language_does_not_apply():
    settings.put("substitutions", {"es": {"gato": "perro"}})
    spoken, edits = substitute.apply("The gato sat.", substitute.rules_for(None, "af_heart"))
    assert spoken == "The gato sat."
    assert edits == []
    # The Spanish voice is the one that gets the rule.
    spoken, edits = substitute.apply("The gato sat.", substitute.rules_for(None, "ef_dora"))
    assert spoken == "The perro sat."
    assert len(edits) == 1


def test_the_any_bucket_applies_to_every_language():
    settings.put("substitutions", {"*": {"gato": "perro"}})
    spoken, _ = substitute.apply("The gato sat.", substitute.rules_for(None, "af_heart"))
    assert spoken == "The perro sat."


# ----------------------------------------------------------------- the knob

def test_the_server_knob_takes_the_rules(client):
    body = {"substitutions": {"en": {"Kokoro": "Koh-KOH-roh"}}}
    response = client.put("/api/settings/server", headers=AUTH, json=body)
    assert response.status_code == 200
    assert response.json()["substitutions"] == {"en": {"*": {"Kokoro": "Koh-KOH-roh"}}}

    bad = client.put("/api/settings/server", headers=AUTH,
                     json={"substitutions": {"en": {"Kokoro": ""}}})
    assert bad.status_code == 400


def test_the_server_knob_keeps_the_case_flag(client):
    rule = {"to": "United States", "case": True}
    body = {"substitutions": {"en": {"US": rule, "Ave.": {"to": "Avenue", "case": False}}}}
    response = client.put("/api/settings/server", headers=AUTH, json=body)
    assert response.status_code == 200
    assert response.json()["substitutions"] == {"en": {"*": {"US": rule, "Ave.": "Avenue"}}}
    assert client.get("/api/settings/server", headers=AUTH).json()["substitutions"] == {
        "en": {"*": {"US": rule, "Ave.": "Avenue"}}}

    bad = client.put("/api/settings/server", headers=AUTH,
                     json={"substitutions": {"en": {"US": {"to": "United States", "case": "yes"}}}})
    assert bad.status_code == 400
    assert '"case"' in bad.json()["detail"]


# -------------------------------------------------------------- the pipeline

def test_the_cache_key_follows_the_words_that_are_spoken():
    plain = tts._key("Kokoro is here.", "af_heart")
    # No rules: the key is what it always was, so every cached clip survives.
    assert plain == tts._key("Kokoro is here.", "af_heart", "Kokoro is here.")
    # A rule that changes what is said is a different clip.
    assert plain != tts._key("Kokoro is here.", "af_heart", "Koh-KOH-roh is here.")


def test_a_case_flag_that_changes_nothing_spoken_leaves_the_cache_key_alone():
    # The key follows the spoken text, so a rule only changes a clip where it fires.
    text = "We trust us."
    rules = {"US": substitute.Rule("United States", True)}
    spoken, _ = substitute.apply(text, rules)
    assert tts._key(text, "af_heart", spoken) == tts._key(text, "af_heart")
    # Flip the flag and the rule now fires on "us": a different clip.
    spoken, _ = substitute.apply(text, {"US": substitute.Rule("United States", False)})
    assert tts._key(text, "af_heart", spoken) != tts._key(text, "af_heart")


def test_synthesis_speaks_the_rule_and_lights_the_original_word(monkeypatch, tmp_path):
    settings.put("substitutions", {"en": {"Kokoro": "Koh-KOH-roh"}})
    asked = []

    async def ask(text, voice, fmt):
        asked.append(text)
        return b"\xff\xfb\x90\x00" + b"\0" * 64, [
            {"word": "Koh", "start": 0.0, "end": 0.3},
            {"word": "KOH", "start": 0.3, "end": 0.6},
            {"word": "roh", "start": 0.6, "end": 0.9},
            {"word": "is", "start": 0.9, "end": 1.1},
            {"word": "here", "start": 1.1, "end": 1.5},
        ]

    monkeypatch.setattr(tts, "_ask_kokoro", ask)
    monkeypatch.setattr(tts, "_probe", lambda: False)
    monkeypatch.setattr(tts, "_CACHE", tmp_path)
    monkeypatch.setattr(tts, "_read_cache", lambda key: None)
    for name in ("_inflight", "_active"):
        monkeypatch.setattr(tts, name, {})
    for name in ("_demand", "_speculative", "_windows"):
        monkeypatch.setattr(tts, name, tts.OrderedDict())

    original = "Kokoro is here."
    result = asyncio.run(_synthesize(original, "af_heart"))

    # The engine was given the substituted words...
    assert asked == ["Koh-KOH-roh is here."]
    # ...and the highlight points at the words on the screen: the three
    # syllables of the replacement all stand for "Kokoro", and the words
    # after it keep their own spans.
    assert [(w["cs"], w["ce"]) for w in result["words"]] == [
        (0, 6), (0, 6), (0, 6), (7, 9), (10, 14)]
    assert "edits" not in result


@pytest.mark.parametrize("how", ["demand", "prefetch"])
def test_a_rule_changed_while_queued_does_not_poison_the_cache(monkeypatch, tmp_path, how):
    """A clip is filed under the words it was asked for, so those are the words
    the engine must be given, whatever the rules say by the time it runs."""
    monkeypatch.setattr(tts, "_CACHE", tmp_path)
    monkeypatch.setattr(tts, "_probe", lambda: False)
    monkeypatch.setattr(tts, "TTS_CONCURRENCY", 1)
    monkeypatch.setattr(tts, "TTS_LOOKAHEAD", 1)
    said = []

    async def run():
        release = asyncio.Event()

        async def ask(text, voice, fmt):
            said.append(text)
            await release.wait()
            return tts._SILENCE_MP3, []

        monkeypatch.setattr(tts, "_ask_kokoro", ask)
        first = asyncio.create_task(_synthesize("First one.", "af_heart"))
        while not said:
            await asyncio.sleep(0)
        if how == "demand":
            queued = asyncio.create_task(_synthesize("Kokoro speaks.", "af_heart"))
            while not tts._demand:
                await asyncio.sleep(0)
        else:
            token = tts.begin_document_request(1, "af_heart")
            tts.prefetch_document(1, "af_heart", token, ["Kokoro speaks."])
            queued = next(reversed(tts._inflight.values()))
        settings.put("substitutions", {"*": {"Kokoro": "Other"}})
        release.set()
        await asyncio.gather(first, queued)
        settings.put("substitutions", {})
        assert (await _synthesize("Kokoro speaks.", "af_heart"))["cached"] is True

    asyncio.run(run())
    assert said == ["First one.", "Kokoro speaks."]


def test_the_pocket_stream_says_the_substitution(monkeypatch):
    settings.put("substitutions", {"en": {"Kokoro": "Koh-KOH-roh"}})
    calls = []

    async def handler(request):
        calls.append(request.content)
        return httpx.Response(200, content=_wav())

    monkeypatch.setattr(tts, "TTS_CONCURRENCY", 1)
    monkeypatch.setattr(tts, "TTS_TIMEOUT", 2)
    monkeypatch.setattr(tts, "POCKET_URL", "http://pocket.invalid")
    monkeypatch.setattr(tts, "_new_synthesis_client",
                        lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    for name in ("_inflight", "_active"):
        monkeypatch.setattr(tts, name, {})
    for name in ("_demand", "_speculative", "_windows"):
        monkeypatch.setattr(tts, name, tts.OrderedDict())

    async def run():
        return [json.loads(frame) async for frame in
                tts.stream_pocket("Kokoro is here.", "af_pocket_alba")]

    frames = asyncio.run(run())
    assert frames[-1]["type"] == "end"
    assert calls == [b"text=Koh-KOH-roh+is+here.&voice_url=alba"]
