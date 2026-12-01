"""All settings in one place. Values can be changed with environment variables (.env file)."""
import os

from dotenv import load_dotenv

load_dotenv()

# Crawl limits - kept small so an audit finishes in about a minute and we stay polite to the site.
DEFAULT_MAX_PAGES = int(os.getenv("DEFAULT_MAX_PAGES", "30"))
MAX_PAGES_LIMIT = int(os.getenv("MAX_PAGES_LIMIT", "100"))      # hard upper limit a user can ask for
MAX_LINK_CHECKS = int(os.getenv("MAX_LINK_CHECKS", "200"))      # extra links we only status-check
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "10"))     # seconds per request
USER_AGENT = os.getenv("USER_AGENT", "SEOAuditBot/1.0 (student assignment)")

# SQLite file where every audit is saved.
DB_PATH = os.getenv("DB_PATH", "audits.db")

# LLM - only used to write the action list. If no key is set, a rule-based list is used instead.
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
LLM_RETRIES = 2            # extra tries when Groq says "busy" (429/503) or times out

# How much each metric counts towards the overall score (must add up to 100).
WEIGHTS = {
    "title_meta": 25,
    "broken_links": 25,
    "h1": 15,
    "image_alt": 15,
    "structured_data": 20,
}
