import tempfile
import wave
from google.genai import types

def transcribe_audio(pcm_bytes: bytes) -> str:
    if not pcm_bytes:
        return ""

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        with wave.open(f, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(pcm_bytes)
        wav_path = f.name

    from google import genai
    client = genai.Client()

    with open(wav_path, "rb") as f:
        audio_part = types.Part.from_bytes(
            data=f.read(),
            mime_type="audio/wav"
        )

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=[
            audio_part,
            "Transcribe exactly. Do not translate."
        ],
        config=types.GenerateContentConfig(
            temperature=0.0,
            max_output_tokens=400,
        ),
    )

    return (response.text or "").strip()
