from pathlib import Path
from typing import Any

from pydantic import BaseModel

from cg.constants import SexOptions
from cg.exc import CgDataError, MissingTumourSampleError
from cg.io.yaml import read_yaml, write_yaml_nextflow_style
from cg.services.analysis_starter.configurator.file_creators.nextflow.params_file.abstract import (
    ParamsFileCreator,
)
from cg.store.models import Case
from cg.store.store import Store


class OncoflowParameters(BaseModel):
    case_id: str
    oncoanalyser_config: Path
    oncoanalyser_nextflow_opts: str
    oncoanalyser_samplesheet: Path
    oncorefiner_config: Path
    oncorefiner_nextflow_opts: str
    outdir: Path
    sample_id_normal: str | None = None
    sample_id_tumor: str
    sex: SexOptions


class OncoflowParamsFileCreator(ParamsFileCreator):
    def __init__(
        self,
        params: Path,
        root: str,
        status_db: Store,
    ):
        self.params = params
        self.root = root
        self.status_db = status_db

    def create(self, case_id: str, file_path: Path, sample_sheet_path: Path) -> Any:
        """Create a params file for a single case."""
        content = self._get_content(case_id=case_id, sample_sheet_path=sample_sheet_path)
        write_yaml_nextflow_style(content=content, file_path=file_path)

    def _get_content(self, case_id: str, sample_sheet_path: Path) -> dict:
        case_parameters: dict = self._get_case_parameters(
            case_id=case_id, sample_sheet_path=sample_sheet_path
        ).model_dump(exclude_none=True)
        workflow_parameters: dict = read_yaml(self.params)
        if duplicate_keys := set(case_parameters.keys()) & set(workflow_parameters.keys()):
            raise CgDataError(f"Duplicate parameter keys found: {duplicate_keys}")
        return case_parameters | workflow_parameters

    def _get_case_parameters(self, case_id: str, sample_sheet_path: Path) -> OncoflowParameters:
        case: Case = self.status_db.get_case_by_internal_id_strict(case_id)
        sample_id_normal = [sample.internal_id for sample in case.samples if not sample.is_tumour]
        sample_id_tumor = [sample.internal_id for sample in case.samples if sample.is_tumour]
        if not sample_id_tumor:
            raise MissingTumourSampleError(f"No tumour sample found in case {case_id}")
        return OncoflowParameters(
            case_id=case_id,
            oncoanalyser_config=case.get_nextflow_config_file_path(self.root),
            oncoanalyser_nextflow_opts=self._get_oncoanalyser_nextflow_opts(case_id),
            oncoanalyser_samplesheet=sample_sheet_path,
            oncorefiner_config=case.get_nextflow_config_file_path(self.root),
            oncorefiner_nextflow_opts=self._get_oncorefiner_nextflow_opts(case_id),
            outdir=case.get_nextflow_analysis_directory(self.root),
            sample_id_normal=sample_id_normal[0] if sample_id_normal else None,
            sample_id_tumor=sample_id_tumor[0],
            sex=case.samples[0].sex,
        )

    @staticmethod
    def _get_oncoanalyser_nextflow_opts(case_id: str) -> str:
        return f'"-resume -revision 3.0.0-with-linx-cobalt-amber-stub-fix  -profile singularity -with-tower https://cg-tower-stage.scilifelab.se/api -name {case_id}_oncoanalyser " Semi Fixed'

    @staticmethod
    def _get_oncorefiner_nextflow_opts(case_id: str) -> str:
        return f'"-resume -revision d876cc0b576892210bc52c1486c3eec3d3aaa1de -profile singularity -with-tower https://cg-tower-stage.scilifelab.se/api -name {case_id}_oncorefiner " Semi Fixed'
