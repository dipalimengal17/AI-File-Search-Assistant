"""Lazy local Sentence Transformers wrapper. No remote inference calls are made."""
import threading
import numpy as np


class EmbeddingError(RuntimeError): pass


class EmbeddingModel:
    def __init__(self, model_name: str):
        self.model_name = model_name
        self._model = None
        self._error = None
        self._lock = threading.Lock()

    @property
    def loaded(self): return self._model is not None

    @property
    def status(self):
        return "Ready (local model loaded)" if self.loaded else (f"Unavailable: {self._error}" if self._error else "Not loaded yet")

    def _load(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    try:
                        from sentence_transformers import SentenceTransformer
                        self._model = SentenceTransformer(self.model_name, device="cpu")
                    except Exception as exc:
                        self._error = str(exc)
                        raise EmbeddingError(f"Unable to load local model {self.model_name}: {exc}") from exc

    def encode(self, texts: list[str]) -> np.ndarray:
        self._load()
        try:
            values = self._model.encode(texts, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
            values = np.asarray(values, dtype=np.float32)
            if values.ndim == 1: values = values.reshape(1, -1)
            if values.shape[1] != 384: raise EmbeddingError(f"Expected 384 dimensional vectors, got {values.shape[1]}")
            return values
        except EmbeddingError: raise
        except Exception as exc: raise EmbeddingError(f"Embedding generation failed: {exc}") from exc
