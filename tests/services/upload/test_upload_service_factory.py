from unittest.mock import create_autospec

import pytest

from cg.constants import Workflow
from cg.models.cg_config import CGConfig, OncoflowConfig
from cg.services.upload.customer_inbox_uploader import CustomerInboxUploader
from cg.services.upload.scout.scout_uploader import ScoutUploader
from cg.services.upload.upload_service_factory import UploadServiceFactory


def test_oncoflow_upload_service():
    # GIVEN a CGConfig with an Oncoflow config
    cg_config: CGConfig = create_autospec(
        CGConfig,
        delivery_path="/delivery",
        oncoflow=create_autospec(OncoflowConfig, root="/root", rank_score_threshold=-100),
    )
    cg_config.get_pipeline_config.return_value = cg_config.oncoflow

    # WHEN getting the upload service for Oncoflow
    service = UploadServiceFactory(cg_config).get_upload_service(Workflow.ONCOFLOW)

    # THEN Scout is uploaded before the customer inbox, which goes last
    assert [type(uploader) for uploader in service.uploaders] == [
        ScoutUploader,
        CustomerInboxUploader,
    ]

    # THEN the hg38 Scout instance is used
    assert service.uploaders[0].scout_api is cg_config.scout_api_38


@pytest.mark.parametrize("workflow", [Workflow.TRANA_16S, Workflow.TRANA_ITS])
def test_trana_upload_service(workflow: Workflow):
    # GIVEN a CGConfig
    cg_config: CGConfig = create_autospec(CGConfig, delivery_path="/delivery")

    # WHEN getting the upload service for Trana
    service = UploadServiceFactory(cg_config).get_upload_service(workflow)

    # THEN only the customer inbox is uploaded
    assert [type(uploader) for uploader in service.uploaders] == [CustomerInboxUploader]


def test_legacy_workflow_not_supported():
    # GIVEN a workflow still on the legacy UploadAPI
    # WHEN getting an upload service
    # THEN an error is raised
    with pytest.raises(NotImplementedError):
        UploadServiceFactory(create_autospec(CGConfig)).get_upload_service(Workflow.RAREDISEASE)
