import os
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise SystemExit("GROQ_API_KEY missing from .env")

client = Groq(api_key=api_key)

audio_path = "/tmp/voicementor_test.wav"

if not Path(audio_path).exists():
    raise SystemExit("Recording not found. Record your voice first.")

with open(audio_path, "rb") as audio:
    transcription = client.audio.transcriptions.create(
        file=(Path(audio_path).name, audio.read()),
        model="whisper-large-v3-turbo",
        response_format="text",
    )

print("\nVOICE MENTOR HEARD:")
print(transcription)
