"""Request and reply formats of the outside services, checked against their documented APIs."""
import json

import httpx
import pytest

from app import config, llm, speech


@pytest.fixture
def post(monkeypatch):
    """Replace httpx.post; returns the list of sent requests and a place to queue replies."""
    sent, replies = [], []

    def fake_post(url, **options):
        sent.append({"url": url, **options})
        status, body = replies.pop(0)
        return httpx.Response(status, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)
    return sent, replies


def chat_reply(content):
    return 200, {"choices": [{"message": {"content": content}}]}


def test_llm_retries_blank_json_and_disables_thinking(post, monkeypatch):
    sent, replies = post
    monkeypatch.setattr(config, "LLM_BASE_URL", "https://api.deepseek.com")
    replies += [chat_reply("   "), chat_reply('{"answer": "సరే"}')]
    assert llm.ask_json("json", "x") == {"answer": "సరే"}
    assert sent[1]["url"].endswith("/chat/completions")
    assert sent[1]["json"]["thinking"] == {"type": "disabled"}


def test_llm_error_is_reported(post):
    post[1].append((402, {"error": "no balance"}))
    with pytest.raises(llm.LLMError, match="402"):
        llm.ask_json("json", "x")


def deepgram_reply(text, confidence):
    return 200, {"results": {"channels": [{"alternatives": [{"transcript": text, "confidence": confidence}]}]}}


def test_deepgram(post, monkeypatch):
    sent, replies = post
    monkeypatch.setattr(config, "DEEPGRAM_API_KEY", "k")
    replies.append(deepgram_reply("ఫీజు ఎంత", 0.9))
    assert speech.transcribe(b"audio", "audio/webm;codecs=opus", "deepgram")["text"] == "ఫీజు ఎంత"
    assert sent[0]["params"]["language"] == "multi" and sent[0]["headers"]["Content-Type"] == "audio/webm"


@pytest.mark.parametrize("text, confidence", [("", 0.9), ("ఏదో", 0.1)])
def test_unclear_speech_asks_the_user_to_repeat(post, monkeypatch, text, confidence):
    monkeypatch.setattr(config, "DEEPGRAM_API_KEY", "k")
    post[1].append(deepgram_reply(text, confidence))
    with pytest.raises(speech.SpeechError) as error:
        speech.transcribe(b"audio", "audio/webm", "deepgram")
    assert error.value.code == "stt_unclear"


def test_sarvam(post, monkeypatch):
    sent, replies = post
    monkeypatch.setattr(config, "SARVAM_API_KEY", "k")
    replies.append((200, {"transcript": "హాజరు ఎంత"}))
    assert speech.transcribe(b"audio", "audio/webm", "sarvam") == {"text": "హాజరు ఎంత", "confidence": None}
    assert sent[0]["data"]["language_code"] == "te-IN"


def test_kannada_letters_from_multilingual_recognition_become_telugu():
    assert "ನಮస్కారం".translate(speech.KANNADA_TO_TELUGU) == "నమస్కారం"
