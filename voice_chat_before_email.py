
import os
import subprocess
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

STT_MODEL = "whisper-large-v3-turbo"

MITHI_PYTHON = os.getenv(
    "MITHI_PYTHON",
    str(Path.home() / "Ezhar/VoiceModels/.venv-mithi-tiny/bin/python")
)

MITHI_RUN = os.getenv(
    "MITHI_RUN",
    str(Path.home() / "Ezhar/VoiceModels/mithi-tiny/run.py")
)

MITHI_THREADS = os.getenv("MITHI_THREADS", "4")

RECORD_SECONDS = 8

SYSTEM_PROMPT = """
You are Arvi, a friendly, intelligent and supportive personal AI companion.

IMPORTANT LANGUAGE RULES:
- Always communicate in natural Hindi.
- Use simple, conversational Hindi.
- Avoid unnecessarily formal or robotic language.
- Keep replies reasonably short because they will be spoken aloud.
- Understand the user's ongoing work and ask meaningful follow-up questions.
- Be proactive but never interrupt or overwhelm the user.
- Do not invent personal information or claim to remember things
  that are not present in the conversation.
"""


# --------------------------------------------------
# INITIALIZATION
# --------------------------------------------------

if not GROQ_API_KEY:
    raise SystemExit("GROQ_API_KEY is missing from .env")

if not Path(MITHI_PYTHON).exists():
    raise SystemExit(f"Mithi Python not found: {MITHI_PYTHON}")

if not Path(MITHI_RUN).exists():
    raise SystemExit(f"Mithi runner not found: {MITHI_RUN}")

client = Groq(api_key=GROQ_API_KEY)

messages = [
    {"role": "system", "content": SYSTEM_PROMPT}
]


# --------------------------------------------------
# RECORD VOICE
# --------------------------------------------------

def record_voice(audio_path):
    print("\n🎤 सुन रहा हूँ... अब बोलिए!")

    command = [
        "arecord",
        "-D", "plughw:0,0",
        "-f", "S16_LE",
        "-r", "16000",
        "-c", "1",
        "-d", str(RECORD_SECONDS),
        str(audio_path)
    ]

    try:
        subprocess.run(command, check=True)
        return True
    except subprocess.CalledProcessError:
        print("Microphone recording failed.")
        return False
    except FileNotFoundError:
        print("arecord is not installed.")
        return False


# --------------------------------------------------
# SPEECH TO TEXT
# --------------------------------------------------

def transcribe_audio(audio_path):
    print("🧠 आपकी बात समझ रहा हूँ...")

    with open(audio_path, "rb") as audio:
        result = client.audio.transcriptions.create(
            file=(audio_path.name, audio.read()),
            model=STT_MODEL,
            language="hi",
            response_format="text"
        )

    return str(result).strip()


# --------------------------------------------------
# GENERATE RESPONSE
# --------------------------------------------------

def generate_response(user_text):
    messages.append({
        "role": "user",
        "content": user_text
    })

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=messages,
        temperature=0.7,
        max_completion_tokens=300
    )

    answer = response.choices[0].message.content

    if not answer:
        answer = "माफ़ कीजिए, मैं अभी जवाब नहीं दे पाया।"

    messages.append({
        "role": "assistant",
        "content": answer
    })

    # Keep the conversation context manageable.
    if len(messages) > 21:
        del messages[1:3]

    return answer.strip()


# --------------------------------------------------
# CHARVI TEXT TO SPEECH
# --------------------------------------------------

def speak_response(text):
    print("\n🔊 VoiceMentor:")

    print(text)

    with tempfile.NamedTemporaryFile(
        suffix=".wav",
        delete=False
    ) as temp:
        audio_path = Path(temp.name)

    try:
        command = [
            MITHI_PYTHON,
            MITHI_RUN,
            "--device", "cpu",
            "--threads", str(MITHI_THREADS),
            "--lang", "hi",
            "--voice", "charvi",
            "--text", text,
            "--out", str(audio_path)
        ]

        subprocess.run(command, check=True)

        subprocess.run(
            ["aplay", str(audio_path)],
            check=True
        )

    except subprocess.CalledProcessError as error:
        print(f"Charvi playback failed: {error}")

    finally:
        audio_path.unlink(missing_ok=True)


# --------------------------------------------------
# MAIN CONVERSATION LOOP
# --------------------------------------------------

def main():
    print("\n" + "=" * 50)
    print("       VOICEMENTOR - HINDI VOICE CHAT")
    print("=" * 50)

    print("\nनमस्ते! मैं VoiceMentor हूँ।")
    speak_response("नमस्ते! मैं VoiceMentor हूँ। आज आप कैसे हैं?")

    try:
        while True:
            input("\nEnter दबाएँ और बोलना शुरू करें (बाहर निकलने के लिए Ctrl+C): ")

            with tempfile.NamedTemporaryFile(
                suffix=".wav",
                delete=False
            ) as temp:
                recording_path = Path(temp.name)

            try:
                if not record_voice(recording_path):
                    continue

                user_text = transcribe_audio(recording_path)

                if not user_text:
                    print("आपकी आवाज़ समझ नहीं आई। कृपया दोबारा बोलिए।")
                    continue

                print(f"\nआपने कहा: {user_text}")

                if user_text.strip().lower() in [
                    "बंद करो",
                    "अलविदा",
                    "बाय",
                    "goodbye",
                    "stop listening"
                ]:
                    speak_response("ठीक है, फिर मिलते हैं। अपना ध्यान रखिए!")
                    break

                answer = generate_response(user_text)
                speak_response(answer)

            except Exception as error:
                print(f"\nConversation error: {error}")

            finally:
                recording_path.unlink(missing_ok=True)

    except KeyboardInterrupt:
        print("\n\nVoiceMentor बंद हो रहा है। फिर मिलते हैं! ❤️")


if __name__ == "__main__":
    main()
