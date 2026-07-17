"""Abstract base class for all SentinelOS ML models."""
from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Any
from core.logging.logger import get_logger
log = get_logger(__name__)

class BaseMLModel(ABC):
    """Abstract base for all SentinelOS ML/rule-based models."""

    def __init__(self) -> None:
        """Initialise base model state."""
        self._is_trained: bool = False

    @property
    def is_trained(self) -> bool:
        """Return True if the model has been trained/fitted."""
        return self._is_trained

    @abstractmethod
    def train(self, X: Any, y: Any) -> None:
        """Train the model.

        Args:
            X: Feature matrix.
            y: Labels.
        """

    @abstractmethod
    def predict(self, X: Any) -> Any:
        """Produce predictions.

        Args:
            X: Input features.

        Returns:
            Predictions.
        """

    def save(self, path: str) -> None:
        """Save model state to *path*.

        Args:
            path: File path.
        """
        import pickle, pathlib
        pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            pickle.dump(self.__dict__, f)
        log.info("%s saved to %s.", self.__class__.__name__, path)

    def load(self, path: str) -> None:
        """Load model state from *path*.

        Args:
            path: File path.
        """
        import pickle
        with open(path, "rb") as f:
            self.__dict__.update(pickle.load(f))
        log.info("%s loaded from %s.", self.__class__.__name__, path)
