import logging
from pathlib import Path
from typing import cast

import rich_click as click

from cg.cli.generate.delivery_report.options import ARGUMENT_CASE_ID
from cg.cli.utils import CLICK_CONTEXT_SETTINGS
from cg.cli.workflow.nf_analysis import OPTION_RESUME, OPTION_REVISION
from cg.constants import Workflow
from cg.models.cg_config import CGConfig, OncoflowConfig
from cg.services.analysis_starter.analysis_starter import AnalysisStarter
from cg.services.analysis_starter.configurator.implementations.nextflow import NextflowConfigurator
from cg.services.analysis_starter.factories.configurator_factory import ConfiguratorFactory
from cg.services.analysis_starter.factories.starter_factory import AnalysisStarterFactory
from cg.services.storing_service import store_analysis_service
from cg.store.models import Analysis, Case

LOG = logging.getLogger(__name__)


@click.group(context_settings=CLICK_CONTEXT_SETTINGS)
def oncoflow():
    """oncoflow analysis workflow"""
    pass


@oncoflow.command()
@ARGUMENT_CASE_ID
@click.pass_obj
def config_case(cg_config: CGConfig, case_id: str):
    """
    Configure an oncoflow case so that it is ready to be run.

    \b
    Creates the following files in the case run directory:
        - CASE_ID_params_file.yaml
        - CASE_ID_nextflow_config.json
        - CASE_ID_samplesheet.csv
        - CASE_ID_deliverables.yaml
    """
    factory = ConfiguratorFactory(cg_config)
    configurator = cast(NextflowConfigurator, factory.get_configurator(Workflow.ONCOFLOW))
    configurator.configure(case_id=case_id)


@oncoflow.command()
@OPTION_REVISION
@OPTION_RESUME
@ARGUMENT_CASE_ID
@click.pass_obj
def run(cg_config: CGConfig, case_id: str, resume: bool, revision: str | None):
    """
    Run a preconfigured oncoflow case.

    \b
    Assumes that the following files exist in the case run directory:
        - CASE_ID_params_file.yaml
        - CASE_ID_nextflow_config.json
        - CASE_ID_samplesheet.csv
    """
    factory = AnalysisStarterFactory(cg_config)
    analysis_starter: AnalysisStarter = factory.get_analysis_starter_for_workflow(Workflow.ONCOFLOW)
    analysis_starter.run(case_id=case_id, resume=resume, revision=revision)


@oncoflow.command()
@OPTION_REVISION
@ARGUMENT_CASE_ID
@click.pass_obj
def start(cg_config: CGConfig, case_id: str, revision: str | None):
    """
    Start an oncoflow case.

    \b
    Configures the case and writes the following files:
        - CASE_ID_params_file.yaml
        - CASE_ID_nextflow_config.json
        - CASE_ID_samplesheet.csv
        - CASE_ID_deliverables.yaml
    and submits the job to the Seqera Platform.
    """
    factory = AnalysisStarterFactory(cg_config)
    analysis_starter: AnalysisStarter = factory.get_analysis_starter_for_workflow(Workflow.ONCOFLOW)
    analysis_starter.start(case_id=case_id, revision=revision)


@oncoflow.command()
@click.pass_obj
def start_available(cg_config: CGConfig) -> None:
    """Starts all available oncoflow cases."""
    LOG.info("Starting oncoflow workflow for all available cases.")
    analysis_starter = AnalysisStarterFactory(cg_config).get_analysis_starter_for_workflow(
        Workflow.ONCOFLOW
    )
    succeeded: bool = analysis_starter.start_available()
    if not succeeded:
        raise click.Abort


@oncoflow.command()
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
    oncoflow_config = cast(OncoflowConfig, cg_config.oncoflow)

    if not force:
        raise NotImplementedError("QC check has yet to be implemented")

    store_analysis_service.store_analysis_output(
        analysis_id=latest_analysis.id,
        root_directory=Path(oncoflow_config.root),
        housekeeper_api=cg_config.housekeeper_api,
        status_db=cg_config.status_db,
    )
