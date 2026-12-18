from abc import ABC, abstractmethod
from pathlib import Path

from cg.store.models import Analysis


class ScoutLoadConfigCreator(ABC):

    @abstractmethod
    def create_file(self, analysis: Analysis) -> Path:
        pass
