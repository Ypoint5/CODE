from __future__ import annotations

import io
import wave
from types import SimpleNamespace

import pytest

from app.adapters.azure_speech import AzureSpeechClient
from app.errors import ProviderError


def _wav_bytes() -> bytes:
    output = io.BytesIO()
    with wave.open(output, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(16000)
        wav_file.writeframes(b"\x00\x00" * 320)
    return output.getvalue()


class _Future:
    def __init__(self, result):
        self.result = result

    def get(self):
        return self.result


class _PushStream:
    def __init__(self, stream_format):
        self.stream_format = stream_format
        self.payload = b""

    def write(self, payload):
        self.payload += payload

    def close(self):
        return None


class _PronunciationConfig:
    def __init__(self, reference_text, grading_system, granularity, enable_miscue):
        self.reference_text = reference_text
        self.applied = False

    def apply_to(self, recognizer):
        self.applied = True
        recognizer.reference_text = self.reference_text


def _fake_sdk():
    synthesis_result = SimpleNamespace(reason="synthesized", audio_data=_wav_bytes())
    recognition_result = SimpleNamespace(reason="recognized", text="This is my school.")

    class SpeechConfig:
        def __init__(self, subscription, region):
            self.subscription = subscription
            self.region = region
            self.speech_synthesis_voice_name = ""

        def set_speech_synthesis_output_format(self, output_format):
            self.output_format = output_format

    class SpeechSynthesizer:
        def __init__(self, speech_config, audio_config):
            self.speech_config = speech_config

        def speak_ssml_async(self, ssml):
            assert "This is my school." in ssml
            return _Future(synthesis_result)

    class SpeechRecognizer:
        def __init__(self, speech_config, audio_config):
            self.speech_config = speech_config
            self.audio_config = audio_config

        def recognize_once_async(self):
            assert self.reference_text == "This is my school."
            assert self.audio_config.stream.payload
            return _Future(recognition_result)

    class PronunciationAssessmentResult:
        def __init__(self, result):
            self.accuracy_score = 90.01
            self.fluency_score = 88.0
            self.completeness_score = 100.0
            self.pronunciation_score = 91.0

    return SimpleNamespace(
        SpeechConfig=SpeechConfig,
        SpeechSynthesizer=SpeechSynthesizer,
        SpeechRecognizer=SpeechRecognizer,
        ResultReason=SimpleNamespace(
            SynthesizingAudioCompleted="synthesized",
            RecognizedSpeech="recognized",
        ),
        SpeechSynthesisOutputFormat=SimpleNamespace(Riff16Khz16BitMonoPcm="wav16"),
        PronunciationAssessmentConfig=_PronunciationConfig,
        PronunciationAssessmentGradingSystem=SimpleNamespace(HundredMark="100"),
        PronunciationAssessmentGranularity=SimpleNamespace(Phoneme="phoneme"),
        PronunciationAssessmentResult=PronunciationAssessmentResult,
        audio=SimpleNamespace(
            AudioStreamFormat=lambda **kwargs: kwargs,
            PushAudioInputStream=_PushStream,
            AudioConfig=lambda stream: SimpleNamespace(stream=stream),
        ),
    )


def test_azure_client_synthesizes_and_scores_in_memory_wav() -> None:
    client = AzureSpeechClient(
        api_key="test-key",
        region="eastus",
        locale="en-US",
        voice="en-US-JennyNeural",
        sdk_module=_fake_sdk(),
    )

    audio = client.synthesize("This is my school.", speech_rate=0.9)
    assessment = client.assess_pronunciation(audio, "This is my school.")

    assert audio.startswith(b"RIFF")
    assert assessment.accuracy_score == 90.01
    assert assessment.stars == 3
    assert assessment.recognized_text == "This is my school."


def test_azure_client_rejects_missing_configuration_before_sdk_use() -> None:
    with pytest.raises(ProviderError) as exc:
        AzureSpeechClient(api_key="", region="eastus", sdk_module=_fake_sdk())

    assert exc.value.status == "missing_api_key"
