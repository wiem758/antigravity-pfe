import os

from dotenv import load_dotenv
from google import genai


_client: genai.Client | None = None


def gemini_est_configure() -> bool:
    load_dotenv()
    return bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))


def obtenir_client_gemini() -> genai.Client:
    global _client
    if _client is None:
        load_dotenv()
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise RuntimeError(
                "Configurez GEMINI_API_KEY ou GOOGLE_API_KEY dans .env."
            )
        _client = genai.Client(api_key=api_key)
    return _client
