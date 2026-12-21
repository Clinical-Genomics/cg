from unittest.mock import Mock, create_autospec

import pytest
from pytest_mock import MockerFixture

from cg.apps.lims.api import LimsAPI
from cg.exc import OrderError
from cg.models.orders.constants import OrderType
from cg.services.orders.validation.order_type_maps import TRANA_16S_SAMPLE_RULES
from cg.services.orders.validation.order_types.trana_16s.models.order import Trana16SOrder
from cg.services.orders.validation.order_types.trana_16s.models.sample import Trana16SSample
from cg.services.orders.validation.service import OrderValidationService
from cg.store.models import Application
from cg.store.store import Store


def test_parse_and_validate_pydantic_error(
    order_validation_service: OrderValidationService, invalid_balsamic_order_to_submit: dict
):
    # GIVEN a raw order that will fail validation and a validation service

    # WHEN parsing and validating the order

    # THEN an OrderError should be raised
    with pytest.raises(OrderError):
        order_validation_service.parse_and_validate(
            raw_order=invalid_balsamic_order_to_submit,
            order_type=OrderType.BALSAMIC,
            user_id=1,
        )


def test_parse_and_validate_trana_order_success(trana_order_to_submit: dict, mocker: MockerFixture):
    # GIVEN a StatusDB with a valid application
    status_db: Store = create_autospec(Store)
    status_db.get_application_by_tag = Mock(
        return_value=create_autospec(
            Application, order_types=[OrderType.TRANA_16S, OrderType.TRANA_ITS]
        )
    )
    status_db.is_application_archived = Mock(return_value=False)
    status_db.get_sample_by_customer_and_name = Mock(return_value=None)

    # GIVEN a valid Trana order and a validation service
    order_validation_service = OrderValidationService(
        lims_api=create_autospec(LimsAPI), store=status_db
    )

    # GIVEN there are validation rules that should be called
    validate_app_compatibility_spy = mocker.spy(
        TRANA_16S_SAMPLE_RULES, "validate_application_compatibility"
    )

    # WHEN parsing and validating the order
    parsed_order = order_validation_service.parse_and_validate(
        raw_order=trana_order_to_submit,
        order_type=OrderType.TRANA_16S,
        user_id=1,
    )

    # THEN the required validation rules were called
    validate_app_compatibility_spy.assert_called_once()

    # THEN the parsed order is as expected
    expected_order = Trana16SOrder(
        customer="cust000",
        delivery_type="analysis",
        name="trana-order",
        project_type=OrderType.TRANA_16S,
        skip_reception_control=False,
        samples=[
            Trana16SSample(name="tranasample1", priority="standard", control=False),
            Trana16SSample(name="tranasample2", priority="standard", control=False),
            Trana16SSample(name="tranasample3", priority="standard", control=False),
            Trana16SSample(name="tranasample4", priority="standard", control=False),
            Trana16SSample(name="trananegativecontrol", priority="standard", control="negative"),
        ],
    )
    expected_order._user_id = 1
    assert parsed_order == expected_order
