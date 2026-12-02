from http import HTTPStatus
from unittest.mock import Mock, create_autospec

from flask.testing import FlaskClient
from pytest_mock import MockerFixture

from cg.server.endpoints import lab_prep_methods
from cg.store.models import LabPrepMethodVersion, Sample
from cg.store.store import Store
from tests.typed_mock import TypedMock, create_typed_mock


def test_apply_lab_prep_method(client: FlaskClient, mocker: MockerFixture):
    # GIVEN a store with a lab prep method version and matching samples
    status_db: TypedMock[Store] = create_typed_mock(Store)
    lab_prep_method_version = create_autospec(LabPrepMethodVersion, id=1)
    sample_1 = create_autospec(Sample, id=1, internal_id="sample_1")
    sample_2 = create_autospec(Sample, id=2, internal_id="sample_2")
    status_db.as_type.get_latest_lab_prep_method_version_by_name = Mock(
        return_value=lab_prep_method_version
    )
    status_db.as_type.get_samples_by_internal_ids = Mock(return_value=[sample_1, sample_2])
    mocker.patch.object(lab_prep_methods, "db", status_db.as_type)

    # GIVEN a request body with a method name and sample internal ids
    request_body = {"method_name": "some_method", "sample_internal_ids": ["sample_1", "sample_2"]}

    # WHEN calling the endpoint to apply the lab prep method
    response = client.post(path="/api/v1/lab-prep-methods/apply", json=request_body)

    # THEN the response should be successful
    assert response.status_code == HTTPStatus.NO_CONTENT

    # THEN the samples were linked to the latest version and the store was committed
    status_db.as_mock.link_samples_to_lab_prep_method_version.assert_called_once_with(
        samples=[sample_1, sample_2], lab_prep_method_version=lab_prep_method_version
    )
    status_db.as_mock.commit_to_store.assert_called_once()


def test_apply_lab_prep_method_unknown_method(client: FlaskClient, mocker: MockerFixture):
    # GIVEN a store without a matching lab prep method version
    status_db: TypedMock[Store] = create_typed_mock(Store)
    status_db.as_type.get_latest_lab_prep_method_version_by_name = Mock(return_value=None)
    mocker.patch.object(lab_prep_methods, "db", status_db.as_type)

    # GIVEN a request body naming an unknown method
    request_body = {"method_name": "unknown_method", "sample_internal_ids": ["sample_1"]}

    # WHEN calling the endpoint to apply the lab prep method
    response = client.post(path="/api/v1/lab-prep-methods/apply", json=request_body)

    # THEN the response should indicate a bad request
    assert response.status_code == HTTPStatus.BAD_REQUEST

    # THEN no links were created
    status_db.as_mock.link_samples_to_lab_prep_method_version.assert_not_called()
    status_db.as_mock.commit_to_store.assert_not_called()


def test_apply_lab_prep_method_unknown_sample(client: FlaskClient, mocker: MockerFixture):
    # GIVEN a store with a lab prep method version but only one of the requested samples exists
    status_db: TypedMock[Store] = create_typed_mock(Store)
    lab_prep_method_version = create_autospec(LabPrepMethodVersion, id=1)
    sample_1 = create_autospec(Sample, id=1, internal_id="sample_1")
    status_db.as_type.get_latest_lab_prep_method_version_by_name = Mock(
        return_value=lab_prep_method_version
    )
    status_db.as_type.get_samples_by_internal_ids = Mock(return_value=[sample_1])
    mocker.patch.object(lab_prep_methods, "db", status_db.as_type)

    # GIVEN a request body with one unknown sample internal id
    request_body = {
        "method_name": "some_method",
        "sample_internal_ids": ["sample_1", "unknown_sample"],
    }

    # WHEN calling the endpoint to apply the lab prep method
    response = client.post(path="/api/v1/lab-prep-methods/apply", json=request_body)

    # THEN the response should indicate a bad request
    assert response.status_code == HTTPStatus.BAD_REQUEST

    # THEN no links were created
    status_db.as_mock.link_samples_to_lab_prep_method_version.assert_not_called()
    status_db.as_mock.commit_to_store.assert_not_called()


def test_apply_lab_prep_method_invalid_request_structure(
    client: FlaskClient, mocker: MockerFixture
):
    # GIVEN a store
    status_db: TypedMock[Store] = create_typed_mock(Store)
    mocker.patch.object(lab_prep_methods, "db", status_db.as_type)

    # GIVEN a request body with an invalid structure
    request_body = {"not_method_name": "some_method"}

    # WHEN calling the endpoint to apply the lab prep method
    response = client.post(path="/api/v1/lab-prep-methods/apply", json=request_body)

    # THEN the response should indicate a bad request
    assert response.status_code == HTTPStatus.BAD_REQUEST

    # THEN no links were created
    status_db.as_mock.commit_to_store.assert_not_called()
