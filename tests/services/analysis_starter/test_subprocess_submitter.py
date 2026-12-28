import subprocess
from pathlib import Path
from unittest.mock import MagicMock, create_autospec

import pytest
from pytest_mock import MockerFixture

from cg.constants import Workflow
from cg.constants.priority import SlurmQos
from cg.services.analysis_starter.configurator.models.balsamic import BalsamicCaseConfig
from cg.services.analysis_starter.configurator.models.microsalt import MicrosaltCaseConfig
from cg.services.analysis_starter.configurator.models.mip_dna import MIPDNACaseConfig
from cg.services.analysis_starter.submitters.subprocess.submitter import (
    SubprocessCaseConfig,
    SubprocessSubmitter,
)


@pytest.mark.parametrize(
    "case_config",
    [
        MicrosaltCaseConfig(
            case_id="case_id",
            binary="binary",
            conda_binary="conda_binary",
            config_file="config_file",
            environment="environment",
            fastq_directory="fastq_directory",
            pipeline_config_path="pipeline_config_path",
        ),
        MIPDNACaseConfig(
            case_id="case_id",
            pipeline_binary="pipeline_binary",
            pipeline_command="analyse rd_dna",
            conda_binary="conda_binary",
            pipeline_config_path="pipeline_config_path",
            conda_environment="conda_environment",
            slurm_qos=SlurmQos.NORMAL,
            use_bwa_mem=False,
            email="my@email.se",
        ),
        BalsamicCaseConfig(
            case_id="case_id",
            account="account",
            binary=Path("balsamic_binary"),
            conda_binary=Path("conda_binary"),
            environment="environment",
            head_job_partition="head_job_partition",
            qos=SlurmQos.LOW,
            sample_config=Path("sample_config"),
            workflow=Workflow.BALSAMIC,
            workflow_profile=Path("/path/to/balsamic"),
        ),
    ],
    ids=["microSALT", "MIP-DNA", "BALSAMIC"],
)
def test_subprocess_submitter_submit(case_config: SubprocessCaseConfig, mocker: MockerFixture):
    # GIVEN a SubProcessSubmitter
    subprocess_submitter = SubprocessSubmitter()

    # GIVEN a case config with a get_start_command method

    # WHEN submitting a case using a valid case config
    mock_run: MagicMock = mocker.patch.object(subprocess, "run")
    subprocess_submitter.submit(case_config)

    # THEN the analysis should have been started
    mock_run.assert_called_once_with(
        args=case_config.get_start_command(),
        shell=True,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def test_subprocess_submitter_failed_command(caplog):
    """A failed command must expose its output and propagate its exit status."""
    case_config = MagicMock()
    case_config.get_start_command.return_value = (
        "printf 'submission output'; printf 'missing directory' >&2; exit 1"
    )

    with pytest.raises(subprocess.CalledProcessError) as error:
        SubprocessSubmitter().submit(case_config)

    assert error.value.returncode == 1
    assert "Submission failed with exit code 1" in caplog.text
    assert "submission output" in caplog.text
    assert "missing directory" in caplog.text


def test_subprocess_submitter_successful_command():
    """Successful submission returns the configuration for tracking."""
    case_config = MagicMock()
    case_config.get_start_command.return_value = "exit 0"

    assert SubprocessSubmitter().submit(case_config) is case_config


def test_microsalt_get_workflow_version(mocker: MockerFixture):
    # GIVEN a SubprocessSubmitter
    subprocess_submitter = SubprocessSubmitter()

    # GIVEN a microSALT case config
    case_config = MicrosaltCaseConfig(
        case_id="case_id",
        binary="binary",
        conda_binary="conda_binary",
        config_file="microSALT.yml",
        environment="S_microSALT",
        fastq_directory="fastq/dir",
        pipeline_config_path="pipeline_config.yaml",
    )

    # GIVEN that running a subprocess works
    mock_run = mocker.patch.object(
        subprocess,
        "run",
        return_value=create_autospec(
            subprocess.CompletedProcess, stdout=b"microSALT, version 4.2.2 \n"
        ),
    )

    # WHEN getting the workflow version
    workflow_version = subprocess_submitter.get_workflow_version(case_config)

    # THEN the subprocess should have been called with the expected call
    mock_run.assert_called_once_with(
        args=f"{case_config.conda_binary} run {case_config.binary} --config {case_config.pipeline_config_path} --version",
        shell=True,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    # THEN the workflow version should have been returned
    assert workflow_version == "4.2.2"
