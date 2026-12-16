from typing import Callable

from cg.services.orders.validation.rules.order.rules import (
    validate_customer_exists,
    validate_order_has_one_negative_control,
    validate_user_belongs_to_customer,
)
from cg.services.orders.validation.rules.sample.rules import (
    validate_application_compatibility,
    validate_application_exists,
    validate_applications_not_archived,
    validate_non_control_sample_names_available,
    validate_sample_names_available,
    validate_sample_names_unique,
)

TRANA_SAMPLE_RULES: list[Callable] = [
    validate_application_compatibility,  # TODO: Add order-type-application for Trana orders
    validate_application_exists,
    validate_applications_not_archived,
    validate_non_control_sample_names_available,  # TODO double check if this is needed
    validate_sample_names_available,
    validate_sample_names_unique,
]
TRANA_ORDER_RULES: list[Callable] = [
    validate_customer_exists,
    validate_user_belongs_to_customer,
    validate_order_has_one_negative_control,
]
