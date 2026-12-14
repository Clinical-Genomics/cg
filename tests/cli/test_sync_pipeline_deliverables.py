from unittest.mock import create_autospec

from click.testing import CliRunner, Result
from pydantic import ValidationError
from pytest_mock import MockerFixture

from cg.cli.sync_pipeline_deliverables import sync_pipeline_deliverables
from cg.models.cg_config import CGConfig
from cg.services.sync_pipeline_deliverables_service import (
    sync_pipeline_deliverables_service as sync_service,
)
from cg.store.store import Store
from tests.typed_mock import TypedMock, create_typed_mock


def test_sync_pipeline_deliverables_success(mocker: MockerFixture):
    cli_runner = CliRunner()

    # GIVEN a CGConfig with a StatusDB
    status_db: TypedMock[Store] = create_typed_mock(Store)
    cg_config: CGConfig = create_autospec(
        CGConfig,
        status_db=status_db.as_type,
    )

    # GIVEN a sync pipeline deliverables service that does not fail
    sync_mock_command = mocker.patch.object(sync_service, "sync")

    # WHEN calling the sync_pipeline_deliverables CLI command
    result: Result = cli_runner.invoke(sync_pipeline_deliverables, obj=cg_config)

    # THEN the command exited successfully
    assert result.exit_code == 0

    # THEN the service was called
    sync_mock_command.assert_called_once_with(cg_config)

    # THEN the changes were committed to StatusDB
    status_db.as_mock.commit_to_store.assert_called_once()


# TODO: finish this test and decide on error handling
def test_sync_pipeline_deliverables_service_fails(mocker: MockerFixture):
    cli_runner = CliRunner()

    # GIVEN a CGConfig with a StatusDB
    status_db: TypedMock[Store] = create_typed_mock(Store)
    cg_config: CGConfig = create_autospec(
        CGConfig,
        status_db=status_db.as_type,
    )

    # GIVEN a sync pipeline deliverables service that fails
    sync_mock_command = mocker.patch.object(sync_service, "sync", side_effect=ValidationError())

    # WHEN calling the sync_pipeline_deliverables CLI command
    result: Result = cli_runner.invoke(sync_pipeline_deliverables, obj=cg_config)

    # THEN the command exited with an error
    assert result.exit_code == "?"

    # THEN the service was called
    sync_mock_command.assert_called_once_with(cg_config)

    # THEN the changes were NOT committed to StatusDB
    status_db.as_mock.commit_to_store.assert_not_called()
