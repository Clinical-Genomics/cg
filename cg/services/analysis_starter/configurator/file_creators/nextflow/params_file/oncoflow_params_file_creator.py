from pathlib import Path
from typing import Any

from pydantic import BaseModel

from cg.constants import SexOptions
from cg.io.yaml import read_yaml, write_yaml_nextflow_style
from cg.services.analysis_starter.configurator.file_creators.nextflow.params_file.abstract import (
    ParamsFileCreator,
)
from cg.store.store import Store


class OncoflowParameters(BaseModel):
    case_id:str
    oncoanalyser_config: Path
    oncoanalyser_samplesheet: Path
    oncorefiner_config: Path
    outdir: Path
    sample_id_normal: str | None = None
    sample_id_tumor:str
    sex: SexOptions




class OncoflowParamsFileCreator(ParamsFileCreator):
    def __init__(
        self,
        params: Path,
        status_db: Store,
    ):
        self.params = params
        self.status_db = status_db

    def create(self, case_id: str, file_path: Path, sample_sheet_path: Path) -> Any:
        """Create a params file for a single case."""
        content = self._get_content()
        write_yaml_nextflow_style(content=content, file_path=file_path)
        pass

    def _get_content(self, case_id=str, case_path: Path, sample_sheet_path: Path):
        workflow_parameters: dict = read_yaml(self.params)
        self._get_case_parameters(case_id=case_id, case_path=case_path, sample_sheet_path=sample_sheet_path)



    def _get_case_parameters(self, case_id:str, case_path: Path, sample_sheet_path: Path) -> OncoflowParameters:

        return OncoflowParameters(
            case_id=case_id,
            oncoanalyser_config= ,
            oncoanalyser_samplesheet=sample_sheet_path,
            oncorefiner_config=,
            outdir=case_path,
            sample_id_normal=,
            sample_id_tumor=,
            sex=,
        )




"""
outdir: 'PATH/TO/OUTDIR'
case_id: 'CASE_ID'
sample_id_tumor: 'TUMOR_SAMPLE_ID'
sample_id_normal: 'NORMAL_SAMPLE_ID'(this is optional.Only
present in TN
analyses)
sex: 'SEX OF THE TUMOR SAMPLE IN STATUS DB'
oncoanalyser_nextflow_opts: '-resume -revision 3.0.0-with-linx-cobalt-amber-stub-fix  -profile singularity'
Fixed
oncoanalyser_config: '/PATH/TO/NEXTFLOW_CONFIG'
oncoanalyser_samplesheet: '/PATH/TO/samplesheet.csv'
oncoanalyser_mode: 'wgts'
Fixed
oncoanalyser_genome: 'GRCh38_hmf'
Fixed
oncorefiner_nextflow_opts: '-resume -revision d876cc0b576892210bc52c1486c3eec3d3aaa1de -profile singularity'
Fixed
oncorefiner_config: '/PATH/TO/NEXTFLOW_CONFIG'
"""
