from cg.services.orders.validation.errors.order_errors import (
    CustomerCannotSkipReceptionControlError,
    CustomerDoesNotExistError,
    IncorrectNumberOfControlsError,
    MultipleNegativeControlError,
    NoNegativeControlError,
    NoNonControlSampleError,
    UserNotAssociatedWithCustomerError,
)
from cg.services.orders.validation.order_types.tomte.models.order import TomteOrder
from cg.services.orders.validation.order_types.trana.models.order import TranaOrder
from cg.services.orders.validation.rules.order.rules import (
    validate_customer_can_skip_reception_control,
    validate_customer_exists,
    validate_order_has_at_least_one_non_control_sample,
    validate_order_has_exactly_one_negative_contro,
    validate_user_belongs_to_customer,
)
from cg.store.models import Customer
from cg.store.store import Store
from tests.store_helpers import StoreHelpers


def test_validate_customer_can_skip_reception_control(base_store: Store, valid_order: TomteOrder):
    # GIVEN an order attempting to skip reception control from a not trusted customer
    customer: Customer = base_store.get_customer_by_internal_id(valid_order.customer)
    customer.is_trusted = False
    valid_order.skip_reception_control = True

    # WHEN validating that the customer can skip reception control
    errors: list[CustomerCannotSkipReceptionControlError] = (
        validate_customer_can_skip_reception_control(order=valid_order, store=base_store)
    )

    # THEN an error should be returned
    assert errors

    # THEN the error should concern the customer not being allowed to skip reception control
    assert isinstance(errors[0], CustomerCannotSkipReceptionControlError)


def test_validate_customer_does_not_exist(base_store: Store, valid_order: TomteOrder):
    # GIVEN an order from an unknown customer
    valid_order.customer = "Unknown customer"

    # WHEN validating that the customer exists
    errors: list[CustomerDoesNotExistError] = validate_customer_exists(
        order=valid_order, store=base_store
    )

    # THEN an error should be returned
    assert errors

    # THEN the error should concern the unknown customer
    assert isinstance(errors[0], CustomerDoesNotExistError)


def test_validate_user_belongs_to_customer(
    base_store: Store, valid_order: TomteOrder, helpers: StoreHelpers
):
    # GIVEN an order for a customer which the logged-in user does not have access to
    customer: Customer = base_store.get_customer_by_internal_id(valid_order.customer)
    helpers.ensure_user(store=base_store, customer=customer)
    customer.users = []

    # WHEN validating that the user belongs to the customer account
    errors: list[UserNotAssociatedWithCustomerError] = validate_user_belongs_to_customer(
        order=valid_order, store=base_store
    )

    # THEN an error should be raised
    assert errors

    # THEN the error should concern the user not belonging to the customer
    assert isinstance(errors[0], UserNotAssociatedWithCustomerError)


def test_validate_admin_bypass(base_store: Store, valid_order: TomteOrder, helpers: StoreHelpers):
    # GIVEN an order for a customer which the logged-in _admin_ user does not have access to
    customer: Customer = base_store.get_customer_by_internal_id(valid_order.customer)
    helpers.ensure_user(store=base_store, customer=customer, is_admin=True)
    customer.users = []

    # WHEN validating that the user belongs to the customer account
    errors: list[UserNotAssociatedWithCustomerError] = validate_user_belongs_to_customer(
        order=valid_order, store=base_store
    )

    # THEN no error should be raised
    assert not errors


def test_validate_order_has_exactly_one_negative_contro_no_error(
    valid_trana_order: TranaOrder,
):
    # GIVEN a Trana order with exactly one negative control sample

    # WHEN validating that the order has exactly one negative control sample
    errors: list[IncorrectNumberOfControlsError] = validate_order_has_exactly_one_negative_contro(
        order=valid_trana_order
    )

    # THEN no error should be raised
    assert not errors


def test_validate_order_has_exactly_one_negative_contro_no_control(
    trana_order_with_no_control: TranaOrder,
):
    # GIVEN a Trana order without a negative control sample

    # WHEN validating that the order has exactly one negative control sample
    errors: list[IncorrectNumberOfControlsError] = validate_order_has_exactly_one_negative_contro(
        order=trana_order_with_no_control
    )

    # THEN a NoNegativeControlError was returned
    assert isinstance(errors[0], NoNegativeControlError)


def test_validate_order_has_exactly_one_negative_contro_multiple_controls(
    trana_order_with_two_controls: TranaOrder,
):
    # GIVEN a Trana order with multiple negative control samples

    # WHEN validating that the order has exactly one negative control sample
    errors: list[IncorrectNumberOfControlsError] = validate_order_has_exactly_one_negative_contro(
        order=trana_order_with_two_controls
    )

    # THEN a MultipleNegativeControlError was returned
    assert isinstance(errors[0], MultipleNegativeControlError)


def test_validate_order_has_at_least_one_non_control_sample_success(
    valid_trana_order: TranaOrder,
):
    # GIVEN a valid Trana order

    # WHEN validating that the order has at least one non-control sample
    errors: list[NoNonControlSampleError] = validate_order_has_at_least_one_non_control_sample(
        valid_trana_order
    )

    # THEN no errors are returned
    assert not errors


def test_validate_order_has_at_least_one_non_control_sample_fail(
    trana_order_control_sample_only: TranaOrder,
):
    # GIVEN a Trana order without a non-control sample

    # WHEN validating that the order has at least one non-control sample
    errors: list[NoNonControlSampleError] = validate_order_has_at_least_one_non_control_sample(
        trana_order_control_sample_only
    )

    # THEN a NoNonControlSampleError was return
    assert isinstance(errors[0], NoNonControlSampleError)
