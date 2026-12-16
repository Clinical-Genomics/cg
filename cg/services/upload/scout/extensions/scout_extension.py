from abc import ABC, abstractmethod
from typing import Any

from cg.models.scout.scout_load_config import ScoutLoadConfig
from cg.store.models import Analysis, CaseSample


class ScoutExtension(ABC):
    """Workflow-specific part of a Scout load config.

    The ScoutConfigBuilder fills in the fields common to all workflows and the file paths given by
    the UploadKeys table. An extension adds the remaining, workflow-specific non-file fields and
    names the strict model the result is validated against.
    """

    load_config_model: type[ScoutLoadConfig]

    @abstractmethod
    def get_case_fields(self, analysis: Analysis) -> dict[str, Any]:
        """Return the workflow-specific case-level fields."""

    @abstractmethod
    def get_sample_fields(self, case_sample: CaseSample) -> dict[str, Any]:
        """Return the workflow-specific fields of one sample."""
