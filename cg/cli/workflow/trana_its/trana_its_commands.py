import logging
from pathlib import Path
from typing import cast

import click

from cg.cli.utils import CLICK_CONTEXT_SETTINGS
from cg.cli.workflow.commands import ARGUMENT_CASE_ID
from cg.cli.workflow.nf_analysis import OPTION_RESUME, OPTION_REVISION
from cg.constants import Workflow
from cg.models.cg_config import CGConfig, TranaConfig
from cg.services.analysis_qc_service import analysis_qc_service
from cg.services.analysis_starter.analysis_starter import AnalysisStarter
from cg.services.analysis_starter.configurator.implementations.nextflow import NextflowConfigurator
from cg.services.analysis_starter.factories.configurator_factory import ConfiguratorFactory
from cg.services.analysis_starter.factories.starter_factory import AnalysisStarterFactory
from cg.services.analysis_upload_service import analysis_upload_service
from cg.services.analysis_upload_service.configurator.file_creators.scout_load.factory import (
    ScoutLoadCreatorFactory,
)
from cg.services.storing_service import store_analysis_service
from cg.store.models import Analysis, Case

LOG = logging.getLogger(__name__)


@click.group(context_settings=CLICK_CONTEXT_SETTINGS)
def trana_its():
    """gms/Trana-ITS analysis workflow"""
    pass


@trana_its.command()
@ARGUMENT_CASE_ID
@click.pass_obj
def config_case(cg_config: CGConfig, case_id: str):
    """
    Configure a Trana ITS case so that it is ready to be run.

    \b
    Creates the following files in the case run directory:
        - CASE_ID_params_file.yaml
        - CASE_ID_nextflow_config.json
        - CASE_ID_samplesheet.csv
    """
    factory = ConfiguratorFactory(cg_config)
    configurator = cast(NextflowConfigurator, factory.get_configurator(Workflow.TRANA_ITS))
    configurator.configure(case_id=case_id)


@trana_its.command()
@OPTION_REVISION
@OPTION_RESUME
@ARGUMENT_CASE_ID
@click.pass_obj
def run(cg_config: CGConfig, case_id: str, resume: bool, revision: str | None):
    """
    Run a preconfigured Trana ITS case.

    \b
    Assumes that the following files exist in the case run directory:
        - CASE_ID_params_file.yaml
        - CASE_ID_nextflow_config.json
        - CASE_ID_samplesheet.csv
    """
    factory = AnalysisStarterFactory(cg_config)
    analysis_starter: AnalysisStarter = factory.get_analysis_starter_for_workflow(
        Workflow.TRANA_ITS
    )
    analysis_starter.run(case_id=case_id, resume=resume, revision=revision)


@trana_its.command()
@OPTION_REVISION
@ARGUMENT_CASE_ID
@click.pass_obj
def start(cg_config: CGConfig, case_id: str, revision: str | None):
    """
    Start a Trana ITS case.

    \b
    Configures the case and writes the following files:
        - CASE_ID_params_file.yaml
        - CASE_ID_nextflow_config.json
        - CASE_ID_samplesheet.csv
    and submits the job to the Seqera Platform.
    """
    factory = AnalysisStarterFactory(cg_config)
    analysis_starter: AnalysisStarter = factory.get_analysis_starter_for_workflow(
        Workflow.TRANA_ITS
    )
    analysis_starter.start(case_id=case_id, revision=revision)


@trana_its.command()
@click.pass_obj
def start_available(cg_config: CGConfig) -> None:
    """Starts all available Trana ITS cases."""
    LOG.info("Starting trana its workflow for all available cases.")
    analysis_starter = AnalysisStarterFactory(cg_config).get_analysis_starter_for_workflow(
        Workflow.TRANA_ITS
    )
    succeeded: bool = analysis_starter.start_available()
    if not succeeded:
        raise click.Abort


@trana_its.command("qc-check")
@ARGUMENT_CASE_ID
@click.pass_obj
def perform_qc_check(cg_config: CGConfig, case_id: str) -> None:
    """
    Perform QC check to the latest analysis of a case.
    Raises:
        AnalysisDoesNotExistError: if the case has no analyses
    """
    case: Case = cg_config.status_db.get_case_by_internal_id_strict(case_id)
    latest_analysis: Analysis = case.get_latest_analysis_strict()
    trana_its_config = cast(TranaConfig, cg_config.trana_its)

    analysis_qc_service.perform_qc(
        root_directory=trana_its_config.root,
        status_db=cg_config.status_db,
        trailblazer_api=cg_config.trailblazer_api,
        analysis_id=latest_analysis.id,
    )


@trana_its.command("store")
@ARGUMENT_CASE_ID
@click.option(
    "--force",
    "-f",
    "force",
    is_flag=True,
    default=False,
    help="Store without performing any QC checks",
)
@click.pass_obj
def store(cg_config: CGConfig, case_id: str, force: bool) -> None:
    """
    Store deliverable files of the latest analysis of a case in Housekeeper.

    Raises:
        AnalysisDoesNotExistError: if the case has no analyses
        click.Abort: If an error occurs during the deliverables file generation, metrics
        validation, or storage processes.
    """
    case: Case = cg_config.status_db.get_case_by_internal_id_strict(case_id)
    latest_analysis: Analysis = case.get_latest_analysis_strict()
    trana_its_config = cast(TranaConfig, cg_config.trana_its)

    if not force:
        analysis_qc_service.perform_qc(
            root_directory=trana_its_config.root,
            status_db=cg_config.status_db,
            trailblazer_api=cg_config.trailblazer_api,
            analysis_id=latest_analysis.id,
        )

    store_analysis_service.store_analysis_output(
        analysis_id=latest_analysis.id,
        root_directory=trana_its_config.root,
        housekeeper_api=cg_config.housekeeper_api,
        status_db=cg_config.status_db,
    )


@trana_its.command("upload")
@ARGUMENT_CASE_ID
@click.pass_obj
def upload(cg_config: CGConfig, case_id: str) -> None:
    """
    Upload deliverables files for the latest analysis of a case to the appropriate destinations.

    Raises:
        AnalysisDoesNotExistError: if the case has no analyses
    """
    case: Case = cg_config.status_db.get_case_by_internal_id_strict(case_id)
    latest_analysis: Analysis = case.get_latest_analysis_strict()
    trana_its_config = cast(TranaConfig, cg_config.trana_its)
    analysis_upload_service.upload_results(
        analysis=latest_analysis,
        base_delivery_path=Path(cg_config.delivery_path),
        housekeeper_api=cg_config.housekeeper_api,
        rsync_service=cg_config.delivery_rsync_service,
        status_db=cg_config.status_db,
        trailblazer_api=cg_config.trailblazer_api,
        scout_load_creator_factory=ScoutLoadCreatorFactory(cg_config),
        workflow_root=Path(trana_its_config.root),
    )
