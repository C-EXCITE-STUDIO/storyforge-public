"""Set up one temporary database before Flask imports, even under unittest discovery."""

import atexit
import logging
import os
import tempfile
from pathlib import Path

storage = tempfile.TemporaryDirectory()
home = Path(storage.name)
os.environ.update(
    STORYFORGE_HOME=str(home),
    DB_PATH=str(home / "p0.db"),
    LLM_API_KEY="offline",
    LLM_BASE_URL="http://127.0.0.1:1/v1",
    WOSHI_ENABLE_LLM_POLISH="false",
    LLM_JSON_API_KEY="",
    LOCAL_MODEL_ENABLED="false",
)


def configure_tests():
    # unittest discovery imports application packages before collecting the test modules.
    from app.config import Config
    from app.models.project import ProjectManager
    from app.models import database

    Config.LLM_API_KEY = os.environ["LLM_API_KEY"]
    Config.LLM_BASE_URL = os.environ["LLM_BASE_URL"]
    Config.LLM_JSON_API_KEY = ""
    Config.LOCAL_MODEL_ENABLED = False
    Config.UPLOAD_FOLDER = str(home / "uploads")
    ProjectManager.PROJECTS_DIR = home / "uploads" / "projects"
    if Path(database.DB_PATH) != home / "p0.db":
        from sqlalchemy import create_engine

        database.DB_PATH = os.environ["DB_PATH"]
        database.engine = create_engine(f"sqlite:///{database.DB_PATH}")
        database.SessionLocal.configure(bind=database.engine)
        database.Base.metadata.create_all(database.engine)


configure_tests()


@atexit.register
def cleanup():
    from app.models.database import engine

    engine.dispose()
    logging.shutdown()
    storage.cleanup()
