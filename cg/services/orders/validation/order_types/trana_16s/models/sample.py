from typing import Annotated

from pydantic import BeforeValidator

from cg.models.orders.sample_base import ContainerEnum, PriorityEnum
from cg.services.orders.validation.models.sample import Sample
from cg.services.orders.validation.order_types.trana_16s.constants import Trana16SControlValues

TRANA_APPLICATION_TAG = "LXOCUSB000"


def validate_trana_16s_control(value: str | None):
    if not value:
        return Trana16SControlValues.NOT_CONTROL
    elif value == "negative":
        return Trana16SControlValues.NEGATIVE
    else:
        raise ValueError(f"Value {value} not accepted as control for Trana sample")


def set_trana_application(value: str | None) -> str:
    return value or TRANA_APPLICATION_TAG


def set_trana_container(value: ContainerEnum | str | None) -> ContainerEnum | str:
    return value or ContainerEnum.no_container


class Trana16SSample(Sample):
    application: Annotated[str, BeforeValidator(set_trana_application)] = TRANA_APPLICATION_TAG
    container: Annotated[ContainerEnum, BeforeValidator(set_trana_container)] = (
        ContainerEnum.no_container
    )
    control: Annotated[Trana16SControlValues, BeforeValidator(validate_trana_16s_control)]
    priority: PriorityEnum
