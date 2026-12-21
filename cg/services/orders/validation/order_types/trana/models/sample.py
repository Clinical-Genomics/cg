from typing import Annotated

from pydantic import BeforeValidator

from cg.models.orders.sample_base import ContainerEnum, PriorityEnum
from cg.services.orders.validation.models.sample import Sample
from cg.services.orders.validation.order_types.trana.constants import TranaControlValues

TRANA_APPLICATION_TAG = "LXOCUSB000"


def _validate_trana_control(value: str | None):
    if not value:
        return TranaControlValues.NOT_CONTROL
    elif value == "negative":
        return TranaControlValues.NEGATIVE
    else:
        raise ValueError(f"Value {value} not accepted as control for Trana sample")


def _set_trana_application(value: str | None) -> str:
    return value or TRANA_APPLICATION_TAG


def _set_trana_container(value: ContainerEnum | str | None) -> ContainerEnum | str:
    return value or ContainerEnum.no_container


class TranaSample(Sample):
    application: Annotated[str, BeforeValidator(_set_trana_application)] = TRANA_APPLICATION_TAG
    container: Annotated[ContainerEnum, BeforeValidator(_set_trana_container)] = (
        ContainerEnum.no_container
    )
    control: Annotated[TranaControlValues, BeforeValidator(_validate_trana_control)]
    priority: PriorityEnum
