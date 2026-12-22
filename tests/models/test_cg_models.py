import logging

import pytest

from cg.constants import Workflow
from cg.models.cg_config import CGConfig
from cg.store.store import Store


def test_instantiate_correct_configs(context_config: dict):
    # GIVEN a dictionary with the basic configs

    # WHEN instantiating a CGConfig object
    config_object = CGConfig(**context_config)

    # THEN assert that it was successfully created
    assert isinstance(config_object, CGConfig)


def test_fetching_the_status_db(context_config: dict, caplog):
    caplog.set_level(logging.DEBUG)
    # GIVEN a dictionary with the basic configs

    # WHEN instantiating a CGConfig object
    config_object = CGConfig(**context_config)

    # THEN assert that the status db exists
    assert isinstance(config_object.status_db, Store)
    # THEN assert that it was communicated that it was instantiated
    assert "Instantiating status db" in caplog.text


def test_api_instantiated_once(context_config: dict, caplog):
    caplog.set_level(logging.DEBUG)
    # GIVEN a dictionary with the basic configs
    # GIVEN a CGConfig object
    config_object = CGConfig(**context_config)

    # WHEN fetching (instantiating) the status_db

    # THEN assert that it was only instantiated once
    config_object.status_db
    assert "Instantiating status db" in caplog.text
    caplog.clear()
    config_object.status_db
    assert "Instantiating status db" not in caplog.text


@pytest.mark.parametrize(
    "workflow, expected_scout_api_name",
    [
        (Workflow.BALSAMIC, "scout_api_37"),
        (Workflow.MIP_DNA, "scout_api_37"),
        (Workflow.RAREDISEASE, "scout_api_38"),
        (Workflow.NALLO, "scout_api_38"),
        (Workflow.ONCOFLOW, "scout_api_38"),
    ],
)
def test_get_scout_api(cg_context: CGConfig, workflow: Workflow, expected_scout_api_name: str):
    # GIVEN a cg config

    # WHEN getting the scout api using workflow
    scout_api = cg_context.get_scout_api(workflow)

    # THEN the correct scout api is returned
    assert scout_api == getattr(cg_context, expected_scout_api_name)


def test_get_scout_api_not_implemented(cg_context: CGConfig):
    # GIVEN a cg config

    # WHEN getting the scout api using workflow
    # THEN an error is raised for workflows without a genome build
    with pytest.raises(NotImplementedError):
        cg_context.get_scout_api(Workflow.MICROSALT)
