import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY not found in .env")

client = Groq(api_key=api_key)

response = client.chat.completions.create(
    model="openai/gpt-oss-20b",
    messages=[
        {
            "role": "system",
            "content": "You are VoiceMentor, an email assistant. Reply only in simple Hindi using Devanagari."
        },
        {
            "role": "user",
            "content": "Summarize this email in two short sentences: Your application has been shortlisted. Please attend the interview on 15 December 2026 at 10 AM."
        }
    ],
    max_completion_tokens=150,
    temperature=0.3
)

print("\nVOICE MENTOR GROQ TEST")
print(response.choices[0].message.content)
