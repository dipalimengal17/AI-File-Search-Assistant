from pathlib import Path
import os

APP_NAME = "Lumen Search"
VERSION = "1.0.0"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
DIMENSION = 384
SUPPORTED_EXTENSIONS = {".txt", ".pdf", ".docx", ".pptx"}
DEFAULT_CHUNK_SIZE = 400
DEFAULT_OVERLAP = 80
APP_DATA = Path(os.environ.get("LOCAL_FILE_SEARCH_HOME", Path.home() / ".local_file_search"))
DATABASE_PATH = APP_DATA / "assistant.sqlite3"
COLORS = {
    "bg": "#0B1120", "sidebar": "#101A2C", "card": "#151F32",
    "accent": "#3B82F6", "text": "#FFFFFF", "muted": "#94A3B8",
    "border": "#263449", "green": "#22C55E", "red": "#EF4444",
}
