from datetime import datetime
from pathlib import Path
from typing import cast

from housekeeper.store.models import File
from pydantic import BaseModel, ConfigDict

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.apps.lims.api import LimsAPI
from cg.constants import Priority
from cg.constants.constants import (
    WORKFLOW_TO_GENOME_VERSION_MAP,
    GenomeBuild,
    SexOptions,
    StatusOptions,
    Workflow,
)
from cg.constants.scout import MAP_PREP_READ_TO_SCOUT_ANALYSIS_TYPE, ScoutAnalysisType, UploadTrack
from cg.constants.subject import SCOUT_PRIORITIZED_STATUS, RelationshipStatus
from cg.io.yaml import write_yaml
from cg.models.cg_config import OncoflowConfig
from cg.services.analysis_uploader.scout_uploader.scout_load_config_creator.scout_load_config_creator import (
    ScoutLoadConfigCreator,
)
from cg.services.sync_pipeline_deliverables_service.models import ScoutLevel
from cg.store.models import Analysis, Case, CaseSample, Sample, UploadKeys
from cg.store.store import Store


class OncoflowScoutConfigSample(BaseModel):
    model_config = ConfigDict(extra="allow")

    analysis_type: ScoutAnalysisType
    father: str
    mother: str
    phenotype: StatusOptions
    sample_id: str
    sample_name: str
    subject_id: str
    sex: SexOptions
    tissue_type: str | None
    tumor_purity: float


class OncoflowScoutConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    analysis_date: datetime
    default_gene_panels: list[str]
    family: str
    family_name: str
    human_genome_build: GenomeBuild
    owner: str
    rank_score_threshold: int
    samples: list[OncoflowScoutConfigSample]
    status: str | None
    synopsis: str | None
    track: UploadTrack


class OncoflowScoutLoadConfigCreator(ScoutLoadConfigCreator):

    def __init__(
        self,
        housekeeper_api: HousekeeperAPI,
        lims_api: LimsAPI,
        oncoflow_config: OncoflowConfig,
        status_db: Store,
    ):
        self.housekeeper_api = housekeeper_api
        self.lims_api = lims_api
        self.oncoflow_config = oncoflow_config
        self.status_db = status_db

    def create_file(self, analysis: Analysis) -> Path:
        sample_configs: list[OncoflowScoutConfigSample] = self._create_sample_load_configs(analysis)
        load_config: OncoflowScoutConfig = self._create_scout_config(
            analysis=analysis, sample_configs=sample_configs
        )

        file_path: Path = analysis.case.get_scout_load_config_path(self.oncoflow_config.root)
        write_yaml(
            content=load_config.model_dump(mode="json", exclude_none=True), file_path=file_path
        )
        return file_path

    def _create_scout_config(
        self, analysis: Analysis, sample_configs: list[OncoflowScoutConfigSample]
    ) -> OncoflowScoutConfig:
        scout_key_by_file_type: dict[str, str] = self._get_scout_key_by_file_type(
            workflow=analysis.workflow, scout_level=ScoutLevel.CASE
        )
        file_paths: dict[str, str] = self._get_file_paths(
            analysis=analysis, scout_key_by_file_type=scout_key_by_file_type
        )
        case: Case = analysis.case
        return OncoflowScoutConfig(
            **file_paths,
            analysis_date=cast(datetime, analysis.completed_at or analysis.started_at),
            default_gene_panels=case.panels,
            family=case.internal_id,
            family_name=case.name,
            human_genome_build=WORKFLOW_TO_GENOME_VERSION_MAP[analysis.workflow],
            owner=case.customer.internal_id,
            rank_score_threshold=self.oncoflow_config.rank_score_threshold,
            samples=sample_configs,
            status=self._get_scout_status(case),
            synopsis=case.synopsis,
            track=UploadTrack.CANCER,
        )

    def _create_sample_load_configs(self, analysis: Analysis) -> list[OncoflowScoutConfigSample]:
        scout_key_by_file_type: dict[str, str] = self._get_scout_key_by_file_type(
            workflow=analysis.workflow, scout_level=ScoutLevel.SAMPLE
        )
        return [
            self._create_sample_load_config(
                analysis=analysis,
                case_sample=case_sample,
                scout_key_by_file_type=scout_key_by_file_type,
            )
            for case_sample in analysis.case.links
        ]

    def _create_sample_load_config(
        self,
        analysis: Analysis,
        case_sample: CaseSample,
        scout_key_by_file_type: dict[str, str],
    ) -> OncoflowScoutConfigSample:
        sample: Sample = case_sample.sample
        file_paths: dict[str, str] = self._get_file_paths(
            analysis=analysis,
            scout_key_by_file_type=scout_key_by_file_type,
            tags={sample.internal_id},
        )
        lims_sample: dict = self.lims_api.sample(sample.internal_id)
        return OncoflowScoutConfigSample(
            **file_paths,
            analysis_type=MAP_PREP_READ_TO_SCOUT_ANALYSIS_TYPE[
                (sample.prep_category, sample.read_type)
            ],
            father=self._get_parent_id(case_sample.father),
            mother=self._get_parent_id(case_sample.mother),
            phenotype=self._get_phenotype(sample),
            sample_id=sample.internal_id,
            sample_name=sample.name,
            sex=sample.sex,
            subject_id=cast(str, sample.subject_id),
            tissue_type=lims_sample.get("source"),
            tumor_purity=lims_sample.get("tumour_purity") or 0,
        )

    def _get_scout_key_by_file_type(
        self, workflow: Workflow, scout_level: ScoutLevel
    ) -> dict[str, str]:
        upload_keys: list[UploadKeys] = self.status_db.get_upload_keys_for_scout(
            workflow=workflow, scout_level=scout_level
        )
        return {key.file_type: cast(str, key.scout_key) for key in upload_keys}

    def _get_file_paths(
        self,
        analysis: Analysis,
        scout_key_by_file_type: dict[str, str],
        tags: set[str] | None = None,
    ) -> dict[str, str]:
        files: list[File] = self.housekeeper_api.files(
            version=analysis.housekeeper_version_id,
            file_types=list(scout_key_by_file_type.keys()),
            tags=tags,
        ).all()
        return {scout_key_by_file_type[cast(str, file.file_type)]: file.full_path for file in files}

    @staticmethod
    def _get_parent_id(parent: Sample | None) -> str:
        return parent.internal_id if parent else RelationshipStatus.HAS_NO_PARENT

    @staticmethod
    def _get_phenotype(sample: Sample) -> StatusOptions:
        return StatusOptions.AFFECTED if sample.is_tumour else StatusOptions.UNAFFECTED

    @staticmethod
    def _get_scout_status(case: Case) -> str | None:
        return SCOUT_PRIORITIZED_STATUS if case.priority >= Priority.priority else None
