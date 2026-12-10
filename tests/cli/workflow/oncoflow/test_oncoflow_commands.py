from pathlib import Path
from unittest.mock import Mock, create_autospec

import pytest
from click.testing import CliRunner
from pytest_mock import MockerFixture

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.cli.workflow.oncoflow.oncoflow_commands import store, store_analysis_service
from cg.models.cg_config import CGConfig, OncoflowConfig
from cg.store.models import Analysis, Case
from cg.store.store import Store
from tests.typed_mock import TypedMock, create_typed_mock


def test_store_force(mocker: MockerFixture):
    # GIVEN a case with an analysis
    case: Case = create_autospec(Case)
    case.get_latest_analysis_strict = Mock(return_value=create_autospec(Analysis, id=2))

    # GIVEN a StatusDB
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_case_by_internal_id_strict = Mock(return_value=case)

    # GIVEN a CGConfig
    cg_config: CGConfig = create_autospec(
        CGConfig,
        housekeeper_api=create_autospec(HousekeeperAPI),
        oncoflow=create_autospec(OncoflowConfig, root="root_dir"),
        status_db=status_db.as_type,
    )

    # GIVEN a mocked StoreAnalysisService
    store_mock = mocker.patch.object(store_analysis_service, "store_analysis_output")

    # WHEN calling store with the analysis with the force flag
    cli_runner = CliRunner()
    cli_runner.invoke(store, ["case_id", "-f"], obj=cg_config)

    # THEN the analysis output was stored with the right parameters
    store_mock.assert_called_once_with(
        analysis_id=2,
        root_directory=Path("root_dir"),
        housekeeper_api=cg_config.housekeeper_api,
        status_db=cg_config.status_db,
    )


def test_store_without_force_not_implemented(mocker: MockerFixture):
    # GIVEN a case with an analysis
    case: Case = create_autospec(Case)
    case.get_latest_analysis_strict = Mock(return_value=create_autospec(Analysis, id=2))

    # GIVEN a StatusDB
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_case_by_internal_id_strict = Mock(return_value=case)

    # GIVEN a CGConfig
    cg_config: CGConfig = create_autospec(
        CGConfig,
        housekeeper_api=create_autospec(HousekeeperAPI),
        oncoflow=create_autospec(OncoflowConfig, root="root_dir"),
        status_db=status_db.as_type,
    )

    # GIVEN a mocked StoreAnalysisService
    store_mock = mocker.patch.object(store_analysis_service, "store_analysis_output")

    # WHEN calling store without the force flag
    # THEN the command fails since QC checks are not implemented
    with pytest.raises(NotImplementedError):
        CliRunner().invoke(store, ["case_id"], obj=cg_config, catch_exceptions=False)

    # THEN nothing was stored
    store_mock.assert_not_called()
