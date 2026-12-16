from abc import ABC, abstractmethod
from pathlib import Path

from cg.store.models import Analysis


class ScoutLoadFileCreator(ABC):
    @abstractmethod
    def create(self, analysis: Analysis, file_path: Path) -> None:
        """Create the Scout load config for the analysis and write it to file_path."""
        ...
