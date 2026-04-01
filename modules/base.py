from abc import ABC, abstractmethod
from typing import Dict, Any

class BaseEnumerator(ABC):
    def __init__(self, aws_context):
        self.ctx = aws_context

    @abstractmethod
    def enumerate(self, word: str) -> Dict[str, Any]:
        pass

    @abstractmethod
    def validate_permissions(self):
        pass
