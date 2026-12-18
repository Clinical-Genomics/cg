from typing import Annotated

from pydantic import BeforeValidator

from cg.models.orders.sample_base import ContainerEnum, PriorityEnum
from cg.services.orders.validation.models.sample import Sample
from cg.services.orders.validation.order_types.trana.constants import (
    TranaControlValues,
)

TRANA_APPLICATION_TAG = "LXOCUSB000"


def validate_trana_control(value: str | None):
    if not value:
        return TranaControlValues.NOT_CONTROL
    elif value == "negative":
        return TranaControlValues.NEGATIVE
    else:
        raise ValueError(f"Value {value} not accepted as control for Trana sample")


class TranaSample(Sample):
    application: str = TRANA_APPLICATION_TAG
    container: ContainerEnum = ContainerEnum.no_container
    control: Annotated[TranaControlValues, BeforeValidator(validate_trana_control)]
    priority: PriorityEnum
