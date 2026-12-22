from collections.abc import Callable
from unittest.mock import Mock, create_autospec

import pytest
from pytest_mock import MockerFixture

from cg.apps.lims.api import LimsAPI
from cg.exc import OrderError
from cg.models.orders.constants import OrderType
from cg.services.orders.validation.order_type_maps import ORDER_TYPE_RULE_SET_MAP, RuleSet
from cg.services.orders.validation.order_types.trana.models.order import TranaOrder
from cg.services.orders.validation.order_types.trana.models.sample import TranaSample
from cg.services.orders.validation.rules.order.rules import (
    validate_customer_exists,
    validate_order_has_at_least_one_non_control_sample,
    validate_order_has_one_negative_control,
    validate_user_belongs_to_customer,
)
from cg.services.orders.validation.rules.sample.rules import (
    validate_application_compatibility,
    validate_application_exists,
    validate_applications_not_archived,
    validate_sample_names_available,
    validate_sample_names_unique,
)
from cg.services.orders.validation.service import OrderValidationService
from cg.store.models import Application
from cg.store.store import Store

TRANA_SAMPLE_RULES: list[Callable] = [
    validate_application_compatibility,
    validate_application_exists,
    validate_applications_not_archived,
    validate_sample_names_available,
    validate_sample_names_unique,
]
TRANA_ORDER_RULES: list[Callable] = [
    validate_customer_exists,
    validate_user_belongs_to_customer,
    validate_order_has_at_least_one_non_control_sample,
    validate_order_has_one_negative_control,
]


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

    # GIVEN that all Trana validation rules are spied on while keeping their real behaviour
    order_rule_spies: list[Mock] = [Mock(wraps=rule) for rule in TRANA_ORDER_RULES]
    sample_rule_spies: list[Mock] = [Mock(wraps=rule) for rule in TRANA_SAMPLE_RULES]
    mocker.patch.dict(
        ORDER_TYPE_RULE_SET_MAP,
        {
            OrderType.TRANA_16S: RuleSet(
                order_rules=order_rule_spies, sample_rules=sample_rule_spies
            )
        },
    )

    # WHEN parsing and validating the order
    parsed_order = order_validation_service.parse_and_validate(
        raw_order=trana_order_to_submit,
        order_type=OrderType.TRANA_16S,
        user_id=1,
    )

    # THEN the parsed order is as expected
    expected_order = TranaOrder(
        customer="cust000",
        delivery_type="analysis",
        name="trana-order",
        project_type=OrderType.TRANA_16S,
        skip_reception_control=False,
        samples=[
            TranaSample(name="tranasample1", priority="standard", control=False),
            TranaSample(name="tranasample2", priority="standard", control=False),
            TranaSample(name="tranasample3", priority="standard", control=False),
            TranaSample(name="tranasample4", priority="standard", control=False),
            TranaSample(name="trananegativecontrol", priority="standard", control="negative"),
        ],
    )
    expected_order._user_id = 1
    assert parsed_order == expected_order

    # THEN all Trana validation rules are called once with the parsed order and the store
    for rule_spy in order_rule_spies + sample_rule_spies:
        rule_spy.assert_called_once_with(order=parsed_order, store=status_db)
