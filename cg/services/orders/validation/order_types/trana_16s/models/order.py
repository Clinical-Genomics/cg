from cg.services.orders.validation.models.order_with_samples import OrderWithSamples
from cg.services.orders.validation.order_types.trana_16s.constants import TranaDeliveryType
from cg.services.orders.validation.order_types.trana_16s.models.sample import TranaSample


# TODO make two different models for Trana16S and TranaITS (based on Balsamic and balsamic-umi)
class TranaOrder(OrderWithSamples[TranaSample]):
    delivery_type: TranaDeliveryType
