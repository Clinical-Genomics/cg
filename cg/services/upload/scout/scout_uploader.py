import logging
from abc import ABC, abstractmethod
from pathlib import Path

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.apps.scout.scoutapi import ScoutAPI
from cg.io.yaml import write_yaml
from cg.meta.upload.scout.uploadscoutapi import UploadScoutAPI
from cg.models.scout.scout_load_config import ScoutLoadConfig
from cg.services.upload.scout.scout_config_builder import ScoutConfigBuilder
from cg.services.upload.uploader import UploadDestination, Uploader
from cg.store.models import Analysis

LOG = logging.getLogger(__name__)


class ScoutPostLoadStep(ABC):
    """A step run after the case is loaded into Scout, e.g. linking RNA files to a related DNA
    case (Tomte, RNAfusion). None are implemented yet."""

    @abstractmethod
    def run(self, analysis: Analysis, scout_api: ScoutAPI, re_upload: bool) -> None:
        """Run the step."""


class ScoutUploader(Uploader):
    """Build, store and load a Scout load config. Workflow-agnostic: everything workflow-specific
    lives in the config builder's extension and in the post-load steps."""

    destination = UploadDestination.SCOUT

    def __init__(
        self,
        config_builder: ScoutConfigBuilder,
        housekeeper_api: HousekeeperAPI,
        root_directory: str | Path,
        scout_api: ScoutAPI,
        post_load_steps: list[ScoutPostLoadStep] | None = None,
    ):
        self.config_builder = config_builder
        self.housekeeper_api = housekeeper_api
        self.root_directory = root_directory
        self.scout_api = scout_api
        self.post_load_steps: list[ScoutPostLoadStep] = post_load_steps or []

    def should_upload(self, analysis: Analysis) -> bool:
        return analysis.data_delivery.includes_scout_delivery

    def upload(self, analysis: Analysis, re_upload: bool) -> None:
        load_config: ScoutLoadConfig = self.config_builder.build(analysis)
        config_path: Path = analysis.case.get_scout_load_config_path(self.root_directory)
        LOG.info(f"Writing Scout load config to {config_path}")
        write_yaml(
            content=load_config.model_dump(mode="json", exclude_none=True), file_path=config_path
        )
        self._add_config_to_housekeeper(analysis=analysis, config_path=config_path)
        self.scout_api.upload(scout_load_config=config_path, force=re_upload)
        for step in self.post_load_steps:
            step.run(analysis=analysis, scout_api=self.scout_api, re_upload=re_upload)

    def _add_config_to_housekeeper(self, analysis: Analysis, config_path: Path) -> None:
        if self.housekeeper_api.files(path=str(config_path)).first():
            LOG.info(f"Scout load config {config_path} already in Housekeeper")
            return
        self.housekeeper_api.add_and_include_file_to_latest_version(
            bundle_name=analysis.case_internal_id,
            file=config_path,
            tags=[UploadScoutAPI.get_load_config_tag()],
        )
