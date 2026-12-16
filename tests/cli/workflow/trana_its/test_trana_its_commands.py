from pathlib import Path
from unittest.mock import Mock, create_autospec

from click.testing import CliRunner
from pytest_mock import MockerFixture

from cg.apps.housekeeper.hk import HousekeeperAPI
from cg.apps.tb.api import TrailblazerAPI
from cg.cli.workflow.trana_its.trana_its_commands import (
    analysis_qc_service,
    analysis_upload_service,
    perform_qc_check,
    store,
    store_analysis_service,
    upload,
)
from cg.exc import MandatoryFileMissingError
from cg.models.cg_config import CGConfig, TranaConfig
from cg.services.analysis_upload_service.configurator.file_creators.scout_load.factory import (
    ScoutLoadCreatorFactory,
)
from cg.services.deliver_files.rsync.service import DeliveryRsyncService
from cg.store.models import Analysis, Case
from cg.store.store import Store
from tests.typed_mock import TypedMock, create_typed_mock


def test_perform_qc_check(mocker: MockerFixture):
    # GIVEN a case with an analysis
    case: Case = create_autospec(Case)
    case.get_latest_analysis_strict = Mock(return_value=create_autospec(Analysis, id=2))

    # GIVEN a StatusDB
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_case_by_internal_id_strict = Mock(return_value=case)

    # GIVEN a CGConfig
    cg_config: CGConfig = create_autospec(
        CGConfig,
        trana_its=create_autospec(TranaConfig, root="root_dir"),
        status_db=status_db.as_type,
        trailblazer_api=create_autospec(TrailblazerAPI),
    )

    # GIVEN an analysis QC service
    perform_qc_mock = mocker.patch.object(analysis_qc_service, "perform_qc")

    # WHEN calling perform_qc_check
    cli_runner = CliRunner()
    cli_runner.invoke(perform_qc_check, ["case_id"], obj=cg_config)

    # THEN we should have fetched the case using the provided case id
    status_db.as_mock.get_case_by_internal_id_strict.assert_called_once_with("case_id")

    # THEN perform_qc was called with the correct parameters
    perform_qc_mock.assert_called_once_with(
        root_directory="root_dir",
        status_db=cg_config.status_db,
        trailblazer_api=cg_config.trailblazer_api,
        analysis_id=2,
    )


def test_store(mocker: MockerFixture):

    # GIVEN a case with an analysis
    case: Case = create_autospec(Case)
    case.get_latest_analysis_strict = Mock(return_value=create_autospec(Analysis, id=2))

    # GIVEN a StatusDB
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_case_by_internal_id_strict = Mock(return_value=case)

    # GIVEN a TrailblazerAPI
    trailblazer_api: TrailblazerAPI = create_autospec(TrailblazerAPI)

    # GIVEN a CGConfig
    cg_config: CGConfig = create_autospec(
        CGConfig,
        housekeeper_api=create_autospec(HousekeeperAPI),
        trana_its=create_autospec(TranaConfig, root="root_dir"),
        status_db=status_db.as_type,
        trailblazer_api=trailblazer_api,
    )

    # GIVEN an analysis_qc_service
    qc_checks_mock = mocker.patch.object(analysis_qc_service, "perform_qc")

    # GIVEN a StoreAnalysisService
    store_mock = mocker.patch.object(store_analysis_service, "store_analysis_output")

    # WHEN calling store with the analysis
    cli_runner = CliRunner()
    cli_runner.invoke(store, ["case_id"], obj=cg_config)

    # THEN the perform_qc_checks function was called
    qc_checks_mock.assert_called_once_with(
        analysis_id=2,
        root_directory="root_dir",
        status_db=status_db.as_type,
        trailblazer_api=trailblazer_api,
    )

    # THEN the store_analysis_output was called with the right parameters
    store_mock.assert_called_once_with(
        analysis_id=2,
        root_directory="root_dir",
        housekeeper_api=cg_config.housekeeper_api,
        status_db=status_db.as_type,
    )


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
        trana_its=create_autospec(TranaConfig, root="root_dir"),
        status_db=status_db.as_type,
        trailblazer_api=create_autospec(TrailblazerAPI),
    )

    # GIVEN an analysis QC spy
    qc_spy = mocker.spy(analysis_qc_service, "perform_qc")

    # GIVEN a StoreAnalysisService
    store_mock = mocker.patch.object(store_analysis_service, "store_analysis_output")

    # WHEN calling store with the analysis with the force flag
    cli_runner = CliRunner()
    cli_runner.invoke(store, ["case_id", "-f"], obj=cg_config)

    # THEN the store_analysis_output was called with the right parameters
    store_mock.assert_called_once_with(
        analysis_id=2,
        root_directory="root_dir",
        housekeeper_api=cg_config.housekeeper_api,
        status_db=status_db.as_type,
    )

    # THEN the qc service was not called
    qc_spy.assert_not_called()


def test_store_fails_qc(mocker: MockerFixture):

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
        trana_its=create_autospec(TranaConfig, root="root_dir"),
        status_db=status_db.as_type,
        trailblazer_api=create_autospec(TrailblazerAPI),
    )

    # GIVEN an analysis_qc_service
    mocker.patch.object(analysis_qc_service, "perform_qc", side_effect=MandatoryFileMissingError)

    # GIVEN a StoreAnalysisService
    store_spy = mocker.spy(store_analysis_service, "store_analysis_output")

    # WHEN trying to store without force flag
    cli_runner = CliRunner()
    result = cli_runner.invoke(store, ["case_id"], obj=cg_config)

    # THEN the command failed
    assert result.exit_code == 1

    # THEN store service should not have been called
    store_spy.assert_not_called()


def test_upload(mocker: MockerFixture):
    # GIVEN a case with an analysis
    case: Case = create_autospec(Case)
    analysis: Analysis = create_autospec(Analysis, id=2)
    case.get_latest_analysis_strict = Mock(return_value=analysis)

    # GIVEN a StatusDB
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_case_by_internal_id_strict = Mock(return_value=case)

    # GIVEN a CGConfig
    cg_config: CGConfig = create_autospec(
        CGConfig,
        delivery_path="delivery/path",
        housekeeper_api=create_autospec(HousekeeperAPI),
        delivery_rsync_service=create_autospec(DeliveryRsyncService),
        trana_its=create_autospec(TranaConfig, root="root_dir"),
        status_db=status_db.as_type,
        trailblazer_api=create_autospec(TrailblazerAPI),
    )

    # GIVEN a Scout load creator factory
    scout_load_creator_factory: ScoutLoadCreatorFactory = create_autospec(ScoutLoadCreatorFactory)
    factory_class_mock = mocker.patch(
        "cg.cli.workflow.trana_its.trana_its_commands.ScoutLoadCreatorFactory",
        return_value=scout_load_creator_factory,
    )

    # GIVEN an analysis upload service
    upload_mock = mocker.patch.object(analysis_upload_service, "upload_results")

    # WHEN calling upload with the case
    cli_runner = CliRunner()
    cli_runner.invoke(upload, ["case_id"], obj=cg_config)

    # THEN we should have fetched the case using the provided case id
    status_db.as_mock.get_case_by_internal_id_strict.assert_called_once_with("case_id")

    # THEN the factory should have been created from the CG config
    factory_class_mock.assert_called_once_with(cg_config)

    # THEN the analysis upload service should have been called
    upload_mock.assert_called_once_with(
        analysis=analysis,
        base_delivery_path=Path(cg_config.delivery_path),
        housekeeper_api=cg_config.housekeeper_api,
        rsync_service=cg_config.delivery_rsync_service,
        status_db=cg_config.status_db,
        trailblazer_api=cg_config.trailblazer_api,
        scout_load_creator_factory=scout_load_creator_factory,
        workflow_root=Path("root_dir"),
    )
