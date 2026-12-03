from http import HTTPStatus

from flask import Blueprint, Response, abort, request
from pydantic import ValidationError

from cg.server.dto.lab_prep_methods.requests import ApplyLabPrepMethodRequest
from cg.server.endpoints.utils import before_request
from cg.server.ext import db
from cg.store.models import LabPrepMethodVersion, Sample

LAB_PREP_METHODS_BLUEPRINT = Blueprint("lab_prep_methods", __name__, url_prefix="/api/v1")
LAB_PREP_METHODS_BLUEPRINT.before_request(before_request)


@LAB_PREP_METHODS_BLUEPRINT.route("/lab-prep-methods/apply", methods=["POST"])
def apply_lab_prep_method():
    """Link a list of samples (by internal_id) to the latest version of a named lab prep method."""
    try:
        apply_request = ApplyLabPrepMethodRequest.model_validate(request.json)
    except ValidationError:
        return abort(HTTPStatus.BAD_REQUEST)

    lab_prep_method_version: LabPrepMethodVersion | None = (
        db.get_latest_lab_prep_method_version_by_name(name=apply_request.method_name)
    )
    if lab_prep_method_version is None:
        return abort(HTTPStatus.BAD_REQUEST)

    samples: list[Sample] = db.get_samples_by_internal_ids(
        internal_ids=apply_request.sample_internal_ids
    )
    if {sample.internal_id for sample in samples} != set(apply_request.sample_internal_ids):
        return abort(HTTPStatus.BAD_REQUEST)

    db.link_samples_to_lab_prep_method_version(
        samples=samples, lab_prep_method_version=lab_prep_method_version
    )
    db.commit_to_store()
    return Response(status=HTTPStatus.NO_CONTENT)
