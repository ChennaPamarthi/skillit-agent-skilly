from pathlib import Path
import os


BASE_DIR = Path(__file__).resolve().parent.parent
# Read simple KEY=value entries without an extra dependency.
env_file = BASE_DIR / ".env"
if env_file.exists():
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-only-change-this-key")
DEBUG = os.getenv("DEBUG", "True").lower() in {"true", "1", "yes"}
ALLOWED_HOSTS = [host.strip() for host in os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if host.strip()]

INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "chatbot",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [], "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.debug", "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth", "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if DATABASE_URL:
    import dj_database_url
    # Serverless functions should release their DB connection after each invocation.
    DATABASES = {"default": dj_database_url.parse(DATABASE_URL, conn_max_age=0, conn_health_checks=True)}
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
AUTH_PASSWORD_VALIDATORS = []
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "chatbot" / "static"]
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
CSRF_COOKIE_SAMESITE = os.getenv("CSRF_COOKIE_SAMESITE", "Lax")
CSRF_COOKIE_SECURE = os.getenv("CSRF_COOKIE_SECURE", "false" if DEBUG else "true").lower() in {"true", "1", "yes"}
MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "20"))
GOOGLE_DRIVE_FOLDER_URL = os.getenv("GOOGLE_DRIVE_FOLDER_URL", "")
ZAPIER_LEAD_WEBHOOK_URL = os.getenv("ZAPIER_LEAD_WEBHOOK_URL", "").strip()


# RAG and model settings. Retrieval threshold is cosine similarity, not distance.
CHROMA_PERSIST_PATH = BASE_DIR / os.getenv("CHROMA_PERSIST_DIRECTORY", "vector_db")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
RETRIEVAL_SIMILARITY_THRESHOLD = float(os.getenv("RETRIEVAL_SIMILARITY_THRESHOLD", "0.42"))
RETRIEVAL_GROUNDED_FALLBACK_THRESHOLD = float(os.getenv("RETRIEVAL_GROUNDED_FALLBACK_THRESHOLD", "0.18"))
CONVERSATION_HISTORY_LIMIT = int(os.getenv("CONVERSATION_HISTORY_LIMIT", "12"))
DEFAULT_LLM_PROVIDER = "groq"
_first_provider = os.getenv("LLM_PROVIDER_1", "groq").strip().lower()
GROQ_MODEL = (os.getenv("LLM_MODEL_1", "").strip() if _first_provider == "groq" else "") or os.getenv(
    "GROQ_MODEL", os.getenv("DEFAULT_LLM_MODEL", "openai/gpt-oss-120b")
)

# The OpenAI Python client works with these provider-compatible chat endpoints.
LLM_PROVIDER_BASE_URLS = {
    "groq": "https://api.groq.com/openai/v1",
    "google": "https://generativelanguage.googleapis.com/v1beta/openai/",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/",
    "openrouter": "https://openrouter.ai/api/v1",
    "zai": "https://api.z.ai/api/paas/v4",
    "cohere": "https://api.cohere.ai/compatibility/v1",
    "nvidia": "https://integrate.api.nvidia.com/v1",
}
LLM_REQUEST_TIMEOUT_SECONDS = float(os.getenv("LLM_REQUEST_TIMEOUT_SECONDS", "10"))
LLM_TOTAL_TIMEOUT_SECONDS = float(os.getenv("LLM_TOTAL_TIMEOUT_SECONDS", "35"))
LLM_RATE_LIMIT_COOLDOWN_SECONDS = float(os.getenv("LLM_RATE_LIMIT_COOLDOWN_SECONDS", "60"))
LLM_TRANSIENT_COOLDOWN_SECONDS = float(os.getenv("LLM_TRANSIENT_COOLDOWN_SECONDS", "12"))
LLM_CONFIG_COOLDOWN_SECONDS = float(os.getenv("LLM_CONFIG_COOLDOWN_SECONDS", "300"))
MLFLOW_EVALUATION_TIMEOUT_SECONDS = int(os.getenv("MLFLOW_EVALUATION_TIMEOUT_SECONDS", "3600"))




