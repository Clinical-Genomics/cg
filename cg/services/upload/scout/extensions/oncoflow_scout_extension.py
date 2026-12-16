from typing import Any

from cg.apps.lims import LimsAPI
from cg.constants.constants import WORKFLOW_TO_GENOME_VERSION_MAP
from cg.constants.subject import PhenotypeStatus
from cg.models.scout.scout_load_config import OncoflowLoadConfig
from cg.services.upload.scout.extensions.scout_extension import ScoutExtension
from cg.store.models import Analysis, CaseSample


class OncoflowScoutExtension(ScoutExtension):
    load_config_model = OncoflowLoadConfig

    def __init__(self, lims_api: LimsAPI, rank_score_threshold: int):
        self.lims_api = lims_api
        self.rank_score_threshold = rank_score_threshold

    def get_case_fields(self, analysis: Analysis) -> dict[str, Any]:
        return {
            "human_genome_build": WORKFLOW_TO_GENOME_VERSION_MAP[analysis.workflow],
            "rank_score_threshold": self.rank_score_threshold,
        }

    def get_sample_fields(self, case_sample: CaseSample) -> dict[str, Any]:
        lims_sample: dict[str, Any] = self.lims_api.sample(case_sample.sample.internal_id)
        return {
            "phenotype": (
                PhenotypeStatus.AFFECTED
                if case_sample.sample.is_tumour
                else PhenotypeStatus.UNAFFECTED
            ),
            "tissue_type": lims_sample.get("source"),
            "tumor_purity": lims_sample.get("tumour_purity") or 0,
        }
