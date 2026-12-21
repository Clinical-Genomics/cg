from unittest.mock import create_autospec

import pytest

from cg.constants import Workflow
from cg.models.cg_config import CGConfig, OncoflowConfig
from cg.services.analysis_uploader.factories.scout_load_config_creator_factory import (
    ScoutLoadConfigCreatorFactory,
)
from cg.services.analysis_uploader.scout_uploader.scout_load_config_creator.oncoflow_scout_load_config_creator import (
    OncoflowScoutLoadConfigCreator,
)


def test_get_scout_load_config_creator_oncoflow():
    # GIVEN a CG config
    cg_config: CGConfig = create_autospec(CGConfig, oncoflow=create_autospec(OncoflowConfig))

    # GIVEN a ScoutLoadConfigCreatorFactory
    factory = ScoutLoadConfigCreatorFactory(cg_config=cg_config)

    # WHEN getting the scout load config creator for Oncoflow
    creator = factory.get_scout_load_config_creator(Workflow.ONCOFLOW)

    # THEN an Oncoflow creator is returned
    assert isinstance(creator, OncoflowScoutLoadConfigCreator)


def test_get_scout_load_config_creator_unsupported_workflow():
    # GIVEN a ScoutLoadConfigCreatorFactory
    factory = ScoutLoadConfigCreatorFactory(cg_config=create_autospec(CGConfig))

    # WHEN getting a creator for an unsupported workflow
    # THEN a NotImplementedError is raised
    with pytest.raises(NotImplementedError):
        factory.get_scout_load_config_creator(Workflow.MICROSALT)
