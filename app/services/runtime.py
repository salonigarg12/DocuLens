import logging
from contextlib import asynccontextmanager
from typing import Any
from urllib.parse import urlsplit

import numpy as np
from fastapi import FastAPI
from google import genai

import app.models  # noqa: F401 - registers ORM models on Base.metadata
from app.config import (
    DATABASE_URL,
    EMBEDDING_MODEL_NAME,
    GOOGLE_API_KEY,
)
from app.database import Base, engine

logger = logging.getLogger(__name__)


class GeminiEmbeddingModel:
    """Drop-in replacement for SentenceTransformer using Google GenAI API."""

    def __init__(self, client: genai.Client, model_name: str):
        self.client = client
        # Fallback to gemini-embedding-2 if .env still has a HuggingFace model name
        self.model_name = (
            "gemini-embedding-2"
            if "/" in model_name or "MiniLM" in model_name
            else model_name
        )

    def encode(
        self,
        sentences: str | list[str],
        convert_to_numpy: bool = True,
        normalize_embeddings: bool = False,
        **kwargs: Any,
    ) -> np.ndarray:
        is_single = isinstance(sentences, str)
        texts = [sentences] if is_single else list(sentences)

        response = self.client.models.embed_content(
            model=self.model_name,
            contents=texts,
        )
        vectors = np.array(
            [e.values for e in response.embeddings],
            dtype="float32",
        )

        if normalize_embeddings:
            norms = np.linalg.norm(vectors, axis=1, keepdims=True)
            vectors = np.divide(vectors, norms, out=vectors, where=norms != 0)

        return vectors[0] if is_single else vectors


google_client: genai.Client | None = None
embedding_model: GeminiEmbeddingModel | None = None

documents: dict[str, dict[str, Any]] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialise database tables and API clients once when the application starts."""
    global google_client, embedding_model

    parsed = urlsplit(DATABASE_URL)
    logger.info(
        "DB target -> scheme=%s host=%s port=%s db=%s",
        parsed.scheme,
        parsed.hostname,
        parsed.port,
        parsed.path.lstrip("/"),
    )

    logger.info("Initialising database tables...")
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables ready.")

    logger.info("Initialising Google GenAI client...")
    google_client = genai.Client(api_key=GOOGLE_API_KEY)
    logger.info("Google GenAI client ready.")

    logger.info("Initialising Gemini embedding wrapper...")
    embedding_model = GeminiEmbeddingModel(
        client=google_client,
        model_name=EMBEDDING_MODEL_NAME,
    )
    logger.info("Embedding wrapper ready.")

    yield

    logger.info("Shutting down DocuLens...")