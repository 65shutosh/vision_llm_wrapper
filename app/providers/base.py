from abc import ABC, abstractmethod
from typing import Any, Dict
from PIL import Image

class Provider(ABC):
    @abstractmethod
    def analyze(self, image: Image.Image) -> Dict[str, Any]:
        """Return a dict matching the schema in app.prompt.SCHEMA_JSON."""
        raise NotImplementedError
