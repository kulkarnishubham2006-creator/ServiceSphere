import os
from dotenv import load_dotenv

# Absolute path to .env file guaranteed relative to config.py
basedir = os.path.abspath(os.path.dirname(__file__))
env_file = os.path.join(basedir, ".env")

# Load environment variables from .env when the file exists.
# override=True so values in .env win over an empty inherited MYSQL_PASSWORD.
if os.path.isfile(env_file):
    load_dotenv(env_file, override=True)
else:
    load_dotenv(env_file)


_PASSWORD_PLACEHOLDERS = {
    "",
    "YOUR_MYSQL_PASSWORD",
    "your_mysql_password",
    "changeme",
    "change-me",
}


def use_sqlite():
    return os.getenv("USE_SQLITE", "").strip().lower() in ("1", "true", "yes")


def missing_db_config_message(reason):
    return (
        f"Database configuration error: {reason}\n\n"
        "ServiceSphere reads MySQL credentials from environment variables, "
        "normally via a .env file next to config.py.\n"
        f"Expected .env path: {env_file}\n"
        f".env present: {os.path.isfile(env_file)}\n\n"
        "Required / supported variable names:\n"
        "  MYSQL_HOST        optional, default localhost\n"
        "  MYSQL_PORT        optional, default 3306\n"
        "  MYSQL_USER        optional, default root\n"
        "  MYSQL_PASSWORD    required (must not be empty or a placeholder)\n"
        "  MYSQL_DATABASE    optional, default local_service_finder\n"
        "  MYSQL_DB          optional alias for MYSQL_DATABASE\n\n"
        "Copy .env.example to .env, then set MYSQL_PASSWORD to your local "
        "MySQL password. Do not put the password in source files."
    )


def load_mysql_password():
    password = os.getenv("MYSQL_PASSWORD")
    if password is None or password.strip() in _PASSWORD_PLACEHOLDERS:
        raise RuntimeError(
            missing_db_config_message(
                "MYSQL_PASSWORD is missing, empty, or still set to a placeholder. "
                "MySQL was previously being contacted with no password "
                "(Access denied ... using password: NO)."
            )
        )
    return password


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "local-services-finder-secret-key-2026")

    # MySQL Database Connection Settings
    MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", 3306))
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "") if use_sqlite() else load_mysql_password()
    MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", os.getenv("MYSQL_DB", "local_service_finder"))
    MYSQL_DB = os.getenv("MYSQL_DATABASE", os.getenv("MYSQL_DB", "local_service_finder"))
    MYSQL_CURSORCLASS = "DictCursor"

    # Application Config
    project_root = os.path.abspath(os.path.join(basedir, ".."))
    frontend_dir = os.path.join(project_root, "frontend")
    UPLOAD_FOLDER = os.path.join(frontend_dir, "static", "uploads") if os.path.isdir(frontend_dir) else os.path.join(basedir, "static", "uploads")
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max upload
    SESSION_COOKIE_SECURE = os.getenv("RENDER", "").strip().lower() in ("true", "1")
    PREFERRED_URL_SCHEME = "https" if SESSION_COOKIE_SECURE else "http"
