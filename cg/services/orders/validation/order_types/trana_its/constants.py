from enum import StrEnum

from cg.constants import DataDelivery
from cg.models.orders.sample_base import ControlEnum


class TranaITSDeliveryType(StrEnum):
    ANALYSIS = DataDelivery.ANALYSIS_FILES
    NO_DELIVERY = DataDelivery.NO_DELIVERY


class TranaITSControlValues(StrEnum):
    NOT_CONTROL = ControlEnum.not_control
    NEGATIVE = ControlEnum.negative
