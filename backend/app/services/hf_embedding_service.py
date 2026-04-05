"""Hugging Face embedding service (API-based, no local model inference)."""

from __future__ import annotations

import os
from typing import Dict, Iterable, List

import httpx
import numpy as np

from app.config import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)


class HFEmbeddingService:
    """Small wrapper for HF feature-extraction API with in-memory vector cache."""

    def __init__(self) -> None:
        self.model_id = settings.EMBEDDING_MODEL_ID
        self.enabled = bool(settings.EMBEDDING_API_ENABLED)
        self.hf_token = os.getenv("HF_TOKEN", "").strip()
        self.base_url = (settings.EMBEDDING_API_URL or "").strip()
        self._cache: Dict[str, np.ndarray] = {}

        if self.enabled and not self.hf_token:
            logger.warning("HF embedding API enabled but HF_TOKEN is missing")

    def _get_embedding_url(self) -> str:
        if self.base_url:
            return self.base_url
        return f"https://router.huggingface.co/hf-inference/models/{self.model_id}"

    @staticmethod
    def _to_vector(raw: object, text: str) -> np.ndarray:
        vec = np.asarray(raw, dtype="float32")

        # Some endpoints may return token-level vectors [T, D]. Mean-pool to [D].
        if vec.ndim == 2:
            vec = vec.mean(axis=0)
        elif vec.ndim > 2:
            vec = vec.reshape(-1, vec.shape[-1]).mean(axis=0)

        if vec.ndim != 1:
            raise RuntimeError(f"Unexpected embedding shape for text='{text[:32]}...': {vec.shape}")

        return vec

    def embed_texts(self, texts: Iterable[str]) -> np.ndarray:
        """Return float32 array [N, D] for input texts using HF API."""
        text_list = [str(t or "").strip() for t in texts]
        if not text_list:
            return np.empty((0, 0), dtype="float32")

        if not self.enabled:
            raise RuntimeError("HF embedding API is disabled")
        if not self.hf_token:
            raise RuntimeError("HF_TOKEN is required for embedding API calls")

        embedding_url = self._get_embedding_url()
        timeout = float(settings.MODEL_API_TIMEOUT_SECONDS)

        vectors: List[np.ndarray] = []
        for text in text_list:
            if text in self._cache:
                vectors.append(self._cache[text])
                continue

            try:
                response = httpx.post(
                    embedding_url,
                    headers={
                        "Authorization": f"Bearer {self.hf_token}",
                        "Content-Type": "application/json",
                    },
                    json={"inputs": text, "options": {"wait_for_model": True}},
                    timeout=timeout,
                )
                response.raise_for_status()
                raw = response.json() if response.content else []
                vec = self._to_vector(raw, text)
            except httpx.HTTPStatusError as e:
                status_code = e.response.status_code if e.response is not None else "unknown"
                body = ""
                try:
                    body = e.response.text[:400] if e.response is not None else ""
                except Exception:
                    body = ""
                raise RuntimeError(
                    f"Embedding API request failed (status={status_code}). URL={embedding_url}. {body}"
                ) from e
            except Exception as e:
                raise RuntimeError(f"Embedding API request failed: {e}") from e

            self._cache[text] = vec
            vectors.append(vec)

        return np.vstack(vectors).astype("float32")


_embedding_service: HFEmbeddingService | None = None


def get_hf_embedding_service() -> HFEmbeddingService:
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = HFEmbeddingService()
    return _embedding_service
