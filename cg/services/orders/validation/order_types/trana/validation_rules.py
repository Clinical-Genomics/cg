from collections.abc import Callable

from cg.services.orders.validation.rules.order.rules import (
    validate_customer_exists,
    validate_order_has_at_least_one_non_control_sample,
    validate_order_has_exactly_one_negative_contro,
    validate_user_belongs_to_customer,
)
from cg.services.orders.validation.rules.sample.rules import (
    validate_application_compatibility,
    validate_application_exists,
    validate_applications_not_archived,
    validate_sample_names_available,
    validate_sample_names_unique,
)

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
    validate_order_has_exactly_one_negative_contro,
]
