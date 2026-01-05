from typing import List, Dict, Optional
from google.genai import types
from google import genai

client = genai.Client()

Turn = Dict[str, str]

def generate_chat(
    current_user_text: str,
    history: Optional[List[Turn]] = None,
    reply_language: str = "same",
) -> str:
    history = history or []

    system = (
        "You are a child-safe AI toy for kids aged 4–12. "
        "Keep answers short, friendly, and safe."
    )

    prompt = [system]

    for turn in history[-5:]:
        prompt.append(f"User: {turn['user']}")
        prompt.append(f"Assistant: {turn['assistant']}")

    prompt.append(f"User: {current_user_text}")
    prompt.append("Assistant:")

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents="\n".join(prompt),
        config=types.GenerateContentConfig(
            max_output_tokens=200,
            temperature=0.5,
        ),
    )

    return (response.text or "").strip()
