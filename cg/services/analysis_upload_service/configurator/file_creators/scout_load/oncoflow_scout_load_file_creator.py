from pathlib import Path
from typing import cast

from housekeeper.store.models import File

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.apps.lims import LimsAPI
from cg.constants.constants import WORKFLOW_TO_GENOME_VERSION_MAP, StatusOptions
from cg.constants.scout import MAP_PREP_READ_TO_SCOUT_ANALYSIS_TYPE, UploadTrack
from cg.constants.subject import RelationshipStatus
from cg.io.yaml import write_yaml
from cg.models.cg_config import OncoflowConfig
from cg.services.analysis_upload_service.configurator.file_creators.scout_load.creator import (
    ScoutLoadFileCreator,
)
from cg.services.analysis_upload_service.configurator.file_creators.scout_load.models import (
    ScoutLoadConfig,
    ScoutLoadSample,
)
from cg.store.models import Analysis, Case, CaseSample, Sample, ScoutLevel, UploadKeys
from cg.store.store import Store


class OncoflowScoutLoadFileCreator(ScoutLoadFileCreator):
    def __init__(
        self,
        housekeeper_api: HousekeeperAPI,
        status_db: Store,
        lims_api: LimsAPI,
        oncoflow_config: OncoflowConfig,
    ):
        self.housekeeper_api = housekeeper_api
        self.status_db = status_db
        self.lims_api = lims_api
        self.oncoflow_config = oncoflow_config

    def create(self, analysis: Analysis, file_path: Path) -> None:
        case: Case = analysis.case
        case_files: dict[str, str] = self._get_files(
            analysis=analysis,
            scout_key_by_file_type=self._get_scout_key_by_file_type(
                analysis=analysis, scout_level=ScoutLevel.CASE
            ),
        )
        sample_scout_key_by_file_type: dict[str, str] = self._get_scout_key_by_file_type(
            analysis=analysis, scout_level=ScoutLevel.SAMPLE
        )
        samples: list[ScoutLoadSample] = [
            self._get_sample(
                analysis=analysis,
                case_sample=case_sample,
                scout_key_by_file_type=sample_scout_key_by_file_type,
            )
            for case_sample in case.links
        ]
        load_config = ScoutLoadConfig(
            **case_files,  # pyright: ignore[reportArgumentType] - keys from UploadKeys, checked by extra=forbid
            analysis_date=analysis.completed_at or analysis.started_at,
            default_gene_panels=case.panels,
            family=case.internal_id,
            family_name=case.name,
            human_genome_build=WORKFLOW_TO_GENOME_VERSION_MAP[analysis.workflow],
            owner=case.customer.internal_id,
            rank_score_threshold=self.oncoflow_config.rank_score_threshold,
            samples=samples,
            synopsis=case.synopsis,
            track=UploadTrack.CANCER,
        )
        write_yaml(content=load_config.model_dump(exclude_none=True), file_path=file_path)

    def _get_sample(
        self, analysis: Analysis, case_sample: CaseSample, scout_key_by_file_type: dict[str, str]
    ) -> ScoutLoadSample:
        sample: Sample = case_sample.sample
        sample_files: dict[str, str] = self._get_files(
            analysis=analysis,
            scout_key_by_file_type=scout_key_by_file_type,
            tags={sample.internal_id},
        )
        lims_sample: dict = self.lims_api.sample(sample.internal_id)
        return ScoutLoadSample(
            **sample_files,  # pyright: ignore[reportArgumentType] - keys from UploadKeys, checked by extra=forbid
            analysis_type=MAP_PREP_READ_TO_SCOUT_ANALYSIS_TYPE[
                (sample.prep_category, sample.read_type)
            ],
            father=(
                case_sample.father.internal_id
                if case_sample.father
                else RelationshipStatus.HAS_NO_PARENT
            ),
            mother=(
                case_sample.mother.internal_id
                if case_sample.mother
                else RelationshipStatus.HAS_NO_PARENT
            ),
            phenotype=self._get_phenotype(case_sample),
            sample_id=sample.internal_id,
            sample_name=sample.name,
            sex=sample.sex,
            subject_id=sample.subject_id,
            tissue_type=lims_sample.get("source"),
            tumor_purity=lims_sample.get("tumour_purity") or 0,
        )

    def _get_scout_key_by_file_type(
        self, analysis: Analysis, scout_level: ScoutLevel
    ) -> dict[str, str]:
        upload_keys: list[UploadKeys] = self.status_db.get_upload_keys_for_scout(
            workflow=analysis.workflow, scout_level=scout_level
        )
        return {key.file_type: cast(str, key.scout_key) for key in upload_keys}

    def _get_files(
        self,
        analysis: Analysis,
        scout_key_by_file_type: dict[str, str],
        tags: set[str] | None = None,
    ) -> dict[str, str]:
        """Return Scout key -> file path for the Housekeeper files of the given file types."""
        files: list[File] = self.housekeeper_api.files(
            version=analysis.housekeeper_version_id,
            file_types=list(scout_key_by_file_type.keys()),
            tags=tags or set(),
        ).all()
        return {scout_key_by_file_type[cast(str, file.file_type)]: file.full_path for file in files}

    @staticmethod
    def _get_phenotype(case_sample: CaseSample) -> StatusOptions:
        return StatusOptions.AFFECTED if case_sample.sample.is_tumour else StatusOptions.UNAFFECTED
