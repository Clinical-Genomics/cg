from cg.models.orders.sample_base import ControlEnum
from cg.services.orders.validation.errors.order_errors import (
    CustomerCannotSkipReceptionControlError,
    CustomerDoesNotExistError,
    IncorrectNumberOfControlsError,
    MultipleNegativeControlError,
    NoNegativeControlError,
    NoNonControlSampleError,
    UserNotAssociatedWithCustomerError,
)
from cg.services.orders.validation.models.order import Order
from cg.services.orders.validation.models.sample import Sample
from cg.services.orders.validation.order_types.trana_16s.models.order import Trana16SOrder
from cg.services.orders.validation.order_types.trana_its.models.order import TranaITSOrder
from cg.store.models import User
from cg.store.store import Store


def validate_customer_exists(
    order: Order,
    store: Store,
    **kwargs,
) -> list[CustomerDoesNotExistError]:
    errors: list[CustomerDoesNotExistError] = []
    if not store.customer_exists(order.customer):
        error = CustomerDoesNotExistError()
        errors.append(error)
    return errors


def validate_user_belongs_to_customer(
    order: Order, store: Store, **kwargs
) -> list[UserNotAssociatedWithCustomerError]:
    user: User = store.get_user_by_entry_id(order._user_id)
    has_access: bool = store.is_user_associated_with_customer(
        user_id=order._user_id,
        customer_internal_id=order.customer,
    )
    errors: list[UserNotAssociatedWithCustomerError] = []
    if not (user.is_admin or has_access):
        error = UserNotAssociatedWithCustomerError()
        errors.append(error)
    return errors


def validate_customer_can_skip_reception_control(
    order: Order,
    store: Store,
    **kwargs,
) -> list[CustomerCannotSkipReceptionControlError]:
    errors: list[CustomerCannotSkipReceptionControlError] = []

    if order.skip_reception_control and not store.is_customer_trusted(order.customer):
        error = CustomerCannotSkipReceptionControlError()
        errors.append(error)
    return errors


def validate_order_has_one_negative_control(
    order: Trana16SOrder | TranaITSOrder, **kwargs
) -> list[IncorrectNumberOfControlsError]:
    errors: list[IncorrectNumberOfControlsError] = []
    controls: list[Sample] = [
        sample for sample in order.samples if sample.control == ControlEnum.negative
    ]

    if len(controls) == 0:
        errors.append(NoNegativeControlError())

    elif len(controls) > 1:
        errors.append(MultipleNegativeControlError())
    return errors


def validate_order_has_at_least_one_non_control_sample(
    order: Trana16SOrder | TranaITSOrder, **kwargs
) -> list[NoNonControlSampleError]:
    errors: list[NoNonControlSampleError] = []
    non_controls: list[bool] = [
        sample.control == ControlEnum.not_control for sample in order.samples
    ]
    if not any(non_controls):
        errors.append(NoNonControlSampleError())
    return errors
