import click

from cg.models.cg_config import CGConfig
from cg.services.sync_pipeline_deliverables_service import sync_pipeline_deliverables_service


# TODO test this method
@click.command("sync-pipeline-deliverables")
@click.pass_obj
def sync_pipeline_deliverables(config: CGConfig):
    sync_pipeline_deliverables_service.sync(config)
    config.status_db.commit_to_store()
