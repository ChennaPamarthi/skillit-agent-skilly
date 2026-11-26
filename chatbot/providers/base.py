"""Common provider contract."""
from abc import ABC, abstractmethod

class BaseProvider(ABC):
    @abstractmethod
    def generate_response(self, messages: list[dict], model: str, temperature: float = 0.3) -> str:
        """Return the assistant's text for a list of role/content messages."""
        raise NotImplementedError
