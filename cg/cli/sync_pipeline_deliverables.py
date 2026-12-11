import click

from cg.models.cg_config import CGConfig
from cg.services.sync_pipeline_deliverables_service import sync_pipeline_deliverables_service


@click.command("sync-pipeline-deliverables")
@click.pass_obj
def sync_pipeline_deliverables(config: CGConfig):
    """
    Sync changes to the pipeline deliverables files for all pipelines using pipeline deliverables
    with upload keys.
    """
    # TODO: error handling
    sync_pipeline_deliverables_service.sync(config)
    config.status_db.commit_to_store()
