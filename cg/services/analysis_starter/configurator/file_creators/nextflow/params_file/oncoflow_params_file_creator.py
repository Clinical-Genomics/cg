from pathlib import Path
from typing import Any

from cg.io.yaml import read_yaml, write_yaml_nextflow_style
from cg.services.analysis_starter.configurator.file_creators.nextflow.params_file.abstract import (
    ParamsFileCreator,
)


class OncoflowParamsFileCreator(ParamsFileCreator):

    def _get_config_file_path

    def create(self, case_id: str, file_path: Path, sample_sheet_path: Path) -> Any:
        """Create a params file for a single case."""
        content = self._get_content()
        write_yaml_nextflow_style(content=content, file_path=file_path)
        pass

    def _get_content(self):
        workflow_parameters: dict = read_yaml(self.params)
