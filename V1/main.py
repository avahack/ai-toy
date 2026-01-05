import os
import hmac
import hashlib
import uuid
import asyncio
from collections import defaultdict, deque
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from services.speech_to_text import transcribe_audio
from services.chat_service import generate_chat
from services.tts import text_to_speech

# ---------------- CONFIG ----------------

IDLE_TIMEOUT = 30  # seconds
WS_SECRET = os.getenv("WS_SECRET")

if not WS_SECRET:
    raise RuntimeError("WS_SECRET missing")

# ---------------- INIT ----------------

app = FastAPI()

# session_id -> state
sessions = {}

# ---------------- HELPERS ----------------

def verify_token(token: str) -> bool:
    expected = hmac.new(
        WS_SECRET.encode(),
        b"esp32",
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(token or "", expected)


class SessionState:
    def __init__(self):
        self.audio = bytearray()
        self.history = deque(maxlen=5)


# ---------------- WEBSOCKET ----------------

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    token = ws.query_params.get("token")
    if not verify_token(token):
        await ws.close(code=1008)
        return

    await ws.accept()
    session_id = str(uuid.uuid4())
    sessions[session_id] = SessionState()

    try:
        while True:
            msg = await asyncio.wait_for(ws.receive(), timeout=IDLE_TIMEOUT)

            # ---- TEXT CONTROL ----
            if "text" in msg:
                command = msg["text"].strip().upper()

                if command == "NEWSESSION":
                    sessions[session_id] = SessionState()
                    await ws.send_text("ACK_NEWSESSION")

                elif command == "SEND":
                    state = sessions.get(session_id)
                    if not state or not state.audio:
                        await ws.send_text("NO_AUDIO")
                        continue

                    # STT
                    user_text = transcribe_audio(state.audio)

                    # CHAT
                    reply = generate_chat(
                        current_user_text=user_text,
                        history=list(state.history)
                    )

                    state.history.append({
                        "user": user_text,
                        "assistant": reply
                    })

                    # TTS
                    audio_path = text_to_speech(reply)

                    with open(audio_path, "rb") as f:
                        while chunk := f.read(2048):
                            await ws.send_bytes(chunk)

                    await ws.send_text("END_OF_AUDIO")
                    state.audio.clear()

                elif command == "ENDSESSION":
                    await ws.send_text("ACK_ENDSESSION")
                    break

                continue

            # ---- AUDIO BYTES ----
            if "bytes" in msg:
                sessions[session_id].audio.extend(msg["bytes"])

    except (WebSocketDisconnect, asyncio.TimeoutError):
        pass
    finally:
        sessions.pop(session_id, None)
