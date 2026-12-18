from unittest.mock import create_autospec

import pytest

from cg.apps.lims.api import LimsAPI
from cg.exc import OrderError
from cg.models.orders.constants import OrderType
from cg.services.orders.validation.service import OrderValidationService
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


def test_parse_and_validate_trana_order(trana_order_to_submit: dict):
    # GIVEN a valid Trana order and a validation service
    order_validation_service = OrderValidationService(
        lims_api=create_autospec(LimsAPI), store=create_autospec(Store)
    )

    # WHEN parsing and validating the order
    parsed_order = order_validation_service.parse_and_validate(
        raw_order=trana_order_to_submit,
        order_type=OrderType.TRANA_16S,
        user_id=1,
    )

    # THEN the parsed order is as expected
    expected_order = "?"
    assert parsed_order == expected_order
