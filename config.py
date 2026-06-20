import os
from pathlib import Path
from dotenv import load_dotenv, set_key

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
TRANSCRIPTS_DIR = BASE_DIR / "transcripts"

TRANSCRIPTS_DIR.mkdir(parents=True, exist_ok=True)

if ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE)
else:
    with open(ENV_FILE, "w") as f:
        f.write("# AI Voice Notes & Meeting Assistant Configuration\n")

def get_api_key():
    """Retrieve the Gemini API key from environment variables."""
    if ENV_FILE.exists():
        load_dotenv(dotenv_path=ENV_FILE, override=True)
    return os.getenv("GEMINI_API_KEY", "")

def save_api_key(api_key):
    """Save the Gemini API key to the .env file."""
    set_key(str(ENV_FILE), "GEMINI_API_KEY", api_key)
    os.environ["GEMINI_API_KEY"] = api_key
