"""The key terms Mia's speech-to-text listens for (mia/stt.py)."""

from livekit.plugins import deepgram

from mia import stt


def test_key_terms_are_a_short_unique_list():
    # Deepgram: a focused list (it caps the total at 500 tokens; long lists backfire).
    assert len(stt.KEYTERMS) == len(set(stt.KEYTERMS)) <= 100
    assert sum(len(t.split()) for t in stt.KEYTERMS) < 200


def test_the_cars_from_real_mishearings_are_listed():
    for term in ("Honda", "Civic", "Nissan", "Sentra", "Tesla", "Model 3", "goodbye"):
        assert term in stt.KEYTERMS


def test_nova3_accepts_the_list(monkeypatch):
    monkeypatch.setenv("DEEPGRAM_API_KEY", "test")
    s = deepgram.STT(model="nova-3", language="en-US", keyterm=stt.KEYTERMS)
    assert s._opts.keyterm == stt.KEYTERMS
