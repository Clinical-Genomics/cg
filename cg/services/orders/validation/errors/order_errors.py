from pydantic import BaseModel


class OrderError(BaseModel):
    field: str
    message: str


class UserNotAssociatedWithCustomerError(OrderError):
    field: str = "customer"
    message: str = "User does not belong to customer"


class CustomerCannotSkipReceptionControlError(OrderError):
    field: str = "skip_reception_control"
    message: str = "Customer cannot skip reception control"


class CustomerDoesNotExistError(OrderError):
    field: str = "customer"
    message: str = "Customer does not exist"


class IncorrectNumberOfControlsError(OrderError):
    field: str = "sample_errors"


class NoNegativeControlError(IncorrectNumberOfControlsError):
    message: str = "The order must contain one negative control sample"


class MultipleNegativeControlError(IncorrectNumberOfControlsError):
    message: str = "The order can not contain more than one negative control sample"


class NoNonControlSampleError(OrderError):
    field: str = "sample_errors"
    message: str = "The order must contain at least one non-control sample"
