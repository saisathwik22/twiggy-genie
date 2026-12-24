import os

from dotenv import load_dotenv
from google import genai


# Load environment variables from the project root .env file.
load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing from the .env file")


client = genai.Client(api_key=GEMINI_API_KEY)

MODEL_NAME = "gemini-3.5-flash-lite"


def test_gemini_connection():
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents="Reply with exactly: Twiggy Genie Gemini connection successful."
    )

    return response.text