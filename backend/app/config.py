from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Backend settings, read from environment variables or backend/.env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db: str = "smart_alarm"
    anthropic_api_key: str = ""
    claude_model: str = "claude-sonnet-5-5"
    fish_api_key: str = ""
    fish_voice_id: str = "59b8d12e87724010a34190047391be4f"  # "F1", clear British; alt Alok b7204d4e40ef4a548c7c8547b7f73492
    api_token: str = "change-me"  # shared secret the iPhone app sends
    github_user: str = ""
    github_token: str = ""
    timezone: str = "America/New_York"
    debug: bool = False
    nango_url: str = ""  # your self-hosted Nango, e.g. https://nango.example.com
    nango_secret_key: str = ""
    nango_drive_integration: str = "google-drive"  # integration id you create in Nango
    nango_drive_connection: str = ""  # connection id created when you log in through Nango
    token_enc_key: str = ""  # Fernet key for stored OAuth tokens; keep it out of the database host
    store: str = "mongo"  # "memory" runs without Atlas, for local dev and UI testing
    # Off by default. Turning it on makes the recall gate real: the day plan and the task list
    # stop answering until the day's quiz is passed or a skip is on the record. Left off until
    # the morning flow has run enough times to be trusted, because a false lock costs a morning.
    enforce_gate: bool = False
    cors_origins: str = "*"  # comma separated; bearer token still guards every data route
    ics_url: str = ""  # Google Calendar "secret address in iCal format"
    gmail_user: str = ""
    gmail_app_password: str = ""  # a Google app password, not the account password
    gemini_api_key: str = ""  # paid-tier key for real users; the free tier trains on inputs
    gemini_model: str = "gemini-3.6-flash"  # pin an explicit id; floating aliases get rerouted
    gemini_fallback_model: str = "gemini-3.5-flash-lite"
    gemini_retries: int = 3  # per model, with backoff, on 429 and 5xx
    google_client_id: str = ""  # from your Google Cloud OAuth client; needed to connect Google Calendar
    google_client_secret: str = ""
    google_redirect_uri: str = ""  # https://<host>/connect/google/callback, registered in Google Cloud
    owner_email: str = ""  # the owner's sign-in, set in Railway like every other variable
    owner_password: str = ""
    owner_name: str = ""
    public_origin: str = ""  # e.g. https://backend-production-xxxx.up.railway.app, if the Host header is not enough
    enable_go_link: bool = True  # the owner's /go/<API_TOKEN> link; turn off once you sign in with a password
    session_days: int = 30  # how long a sign-in lasts without signing in again
    default_user_id: str = "eli"  # the user the single API token belongs to, until accounts exist
    fruits_dir: str = "app/fruits/manifests"  # folder of fruit manifests (YAML), relative to the backend folder
    fruit_text_max_chars: int = 4000  # one fruit's output is cut to this so no fruit floods the prompt


@lru_cache
def get_settings() -> Settings:
    return Settings()
