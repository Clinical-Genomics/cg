from enum import StrEnum

from cg.constants import DataDelivery
from cg.models.orders.sample_base import ControlEnum


class TranaDeliveryType(StrEnum):
    ANALYSIS = DataDelivery.ANALYSIS_FILES
    NO_DELIVERY = DataDelivery.NO_DELIVERY


class TranaControlValues(StrEnum):
    NOT_CONTROL = ControlEnum.not_control  #
    NEGATIVE = ControlEnum.negative
