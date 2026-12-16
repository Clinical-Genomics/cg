from enum import StrEnum

from cg.constants import DataDelivery


class TranaDeliveryType(StrEnum):
    ANALYSIS = DataDelivery.ANALYSIS_FILES
    NO_DELIVERY = DataDelivery.NO_DELIVERY
