from typing import Annotated

from pydantic import BeforeValidator

from cg.services.orders.validation.order_types.trana_16s.models.sample import Trana16SSample
from cg.services.orders.validation.order_types.trana_its.constants import TranaITSControlValues


def validate_trana_its_control(value: str | None):
    if not value:
        return TranaITSControlValues.NOT_CONTROL
    elif value == "negative":
        return TranaITSControlValues.NEGATIVE
    else:
        raise ValueError(f"Value {value} not accepted as control for Trana ITS sample")


class TranaITSSample(Trana16SSample):
    control: Annotated[TranaITSControlValues, BeforeValidator(validate_trana_its_control)]
