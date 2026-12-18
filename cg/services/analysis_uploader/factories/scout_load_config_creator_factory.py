from typing import cast

from cg.constants.constants import Workflow
from cg.models.cg_config import CGConfig, OncoflowConfig
from cg.services.analysis_uploader.scout_uploader.scout_load_config_creator.oncoflow_scout_load_config_creator import (
    OncoflowScoutLoadConfigCreator,
)
from cg.services.analysis_uploader.scout_uploader.scout_load_config_creator.scout_load_config_creator import (
    ScoutLoadConfigCreator,
)


class ScoutLoadConfigCreatorFactory:
    # TODO Test
    def __init__(self, cg_config: CGConfig):
        self.cg_config = cg_config

    def get_scout_load_config_creator(self, workflow: Workflow) -> ScoutLoadConfigCreator:

        match workflow:
            case Workflow.ONCOFLOW:
                return OncoflowScoutLoadConfigCreator(
                    housekeeper_api=self.cg_config.housekeeper_api,
                    lims_api=self.cg_config.lims_api,
                    oncoflow_config=cast(OncoflowConfig, self.cg_config.oncoflow),
                    status_db=self.cg_config.status_db,
                )
            case _:
                raise NotImplementedError(f"No scout load config creator for workflow {workflow}.")
