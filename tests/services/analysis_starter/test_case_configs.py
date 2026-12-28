from pathlib import Path

import pytest

from cg.constants import Workflow
from cg.constants.priority import SlurmQos
from cg.services.analysis_starter.configurator.models.balsamic import BalsamicCaseConfig
from cg.services.analysis_starter.configurator.models.microsalt import MicrosaltCaseConfig
from cg.services.analysis_starter.configurator.models.mip_dna import MIPDNACaseConfig


@pytest.mark.parametrize("qc_only", [False, True])
def test_microsalt_get_start_command(qc_only: bool):
    # GIVEN a microSALT case config
    microsalt_case_config = MicrosaltCaseConfig(
        binary="/path/to/microsalt/binary",
        case_id="microsalt_case",
        conda_binary="/path/to/conda/binary",
@pytest.mark.parametrize(
    "qc_only, expected_qc_flag",
    [(False, ""), (True, " --qc-only")],
    ids=["Full analysis", "QC only"],
)
def test_microsalt_get_start_command(qc_only: bool, expected_qc_flag: str):
    # GIVEN a microSALT case config
    microsalt_case_config = MicrosaltCaseConfig(
        binary="/path/to/microsalt/binary",
        case_id="microsalt_case",
        conda_binary="/path/to/conda/binary",
        config_file="/path/to/microsalt_case/config.json",
        environment="S_microsalt",
        fastq_directory="/path/to/microsalt_case/fastq",
        pipeline_config_path="/path/to/microsalt/pipeline/config.json",
        qc_only=qc_only,
    )

    # WHEN getting the start command
    start_command: str = microsalt_case_config.get_start_command()

    # THEN the command is as expected
    expected_command = (
        f"{microsalt_case_config.conda_binary} run --name {microsalt_case_config.environment} "
        f"{microsalt_case_config.binary} --config {microsalt_case_config.pipeline_config_path} analyse {microsalt_case_config.config_file} "
        f"--input {microsalt_case_config.fastq_directory}{expected_qc_flag}"
    )

    assert start_command == expected_command


def test_mip_dna_get_start_command_no_flags_set():
    # GIVEN a case id
    case_id = "case_id"

    # GIVEN a MIP-DNA case config
    mip_case_config = MIPDNACaseConfig(
        conda_binary="/path/to/conda",
        conda_environment="environment",
        case_id=case_id,
        email="email@scilifelab.se",
        pipeline_binary="/path/to/pipeline/binary",
        pipeline_command="analyse rd_dna",
        pipeline_config_path="/path/to/pipeline/config.yaml",
        slurm_qos=SlurmQos.NORMAL,
        use_bwa_mem=False,
    )

    # WHEN getting the start command
    start_command: str = mip_case_config.get_start_command()

    # THEN the command is as expected
    expected_command = (
        f"{mip_case_config.conda_binary} run --name {mip_case_config.conda_environment} {mip_case_config.pipeline_binary} analyse rd_dna"
        f" --config {mip_case_config.pipeline_config_path} {case_id} --slurm_quality_of_service "
        f"{mip_case_config.slurm_qos} --email {mip_case_config.email}"
    )
    assert start_command == expected_command


def test_mip_dna_get_start_command_all_flags_set():
    # GIVEN a case id
    case_id = "case_id"

    # GIVEN a MIP-DNA case config
    mip_case_config = MIPDNACaseConfig(
        conda_binary="/path/to/conda",
        conda_environment="environment",
        case_id=case_id,
        email="email@scilifelab.se",
        pipeline_binary="/path/to/pipeline/binary",
        pipeline_command="analyse rd_dna",
        pipeline_config_path="/path/to/pipeline/config.yaml",
        slurm_qos=SlurmQos.NORMAL,
        start_after="retroseq_bread",
        start_with="smile_bread",
        use_bwa_mem=True,
    )

    # WHEN getting the start command
    start_command: str = mip_case_config.get_start_command()

    # THEN the command is as expected
    expected_command = (
        f"{mip_case_config.conda_binary} run --name {mip_case_config.conda_environment} {mip_case_config.pipeline_binary} analyse rd_dna"
        f" --config {mip_case_config.pipeline_config_path} {case_id} --slurm_quality_of_service "
        f"{mip_case_config.slurm_qos} --email {mip_case_config.email} "
        f"--start_after_recipe {mip_case_config.start_after} "
        f"--start_with_recipe {mip_case_config.start_with} "
        f"--bwa_mem 1 "
        f"--bwa_mem2 0"
    )
    assert start_command == expected_command


def test_balsamic_get_start_command_no_flags_set():
    # GIVEN a Balsamic case config
    balsamic_case_config = BalsamicCaseConfig(
        account="balsamic_account",
        binary=Path("/path/to/balsamic_binary"),
        conda_binary=Path("/path/to/conda"),
        case_id="case_id",
        environment="balsamic_environment",
        head_job_partition="head_job_partition",
        sample_config=Path("/path/to/sample/config"),
        qos=SlurmQos.NORMAL,
        workflow=Workflow.BALSAMIC,
        workflow_profile=Path("/path/to/balsamic"),
    )

    # WHEN getting the start command
    start_command: str = balsamic_case_config.get_start_command()

    # THEN the command is as expected
    expected_command = (
        "/path/to/conda run "
        "--name balsamic_environment "
        "/path/to/balsamic_binary run analysis "
        "--account balsamic_account "
        "--qos normal "
        "--sample-config /path/to/sample/config "
        "--headjob-partition head_job_partition "
        "--run-analysis "
        "--workflow-profile /path/to/balsamic"
    )
    assert start_command == expected_command


def test_balsamic_get_start_command_all_flags_set():
    # GIVEN a Balsamic case config
    balsamic_case_config = BalsamicCaseConfig(
        account="balsamic_account",
        binary=Path("/path/to/balsamic_binary"),
        conda_binary=Path("/path/to/conda"),
        case_id="case_id",
        environment="balsamic_environment",
        head_job_partition="head_job_partition",
        sample_config=Path("/path/to/sample/config"),
        qos=SlurmQos.NORMAL,
        workflow=Workflow.BALSAMIC,
        workflow_profile=Path("/path/to/workflow/profile"),
    )

    # WHEN getting the start command
    start_command: str = balsamic_case_config.get_start_command()

    # THEN the command is as expected
    expected_command = (
        "/path/to/conda run "
        "--name balsamic_environment "
        "/path/to/balsamic_binary run analysis "
        "--account balsamic_account "
        "--qos normal "
        "--sample-config /path/to/sample/config "
        "--headjob-partition head_job_partition "
        "--run-analysis "
        "--workflow-profile /path/to/workflow/profile"
    )
    assert start_command == expected_command
