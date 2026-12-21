from cg.services.orders.validation.models.order_with_samples import OrderWithSamples
from cg.services.orders.validation.order_types.trana.constants import TranaDeliveryType
from cg.services.orders.validation.order_types.trana.models.sample import TranaSample


class TranaOrder(OrderWithSamples[TranaSample]):
    delivery_type: TranaDeliveryType
