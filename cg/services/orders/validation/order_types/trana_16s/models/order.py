from cg.services.orders.validation.models.order_with_samples import OrderWithSamples
from cg.services.orders.validation.order_types.trana_16s.constants import Trana16SDeliveryType
from cg.services.orders.validation.order_types.trana_16s.models.sample import Trana16SSample


class Trana16SOrder(OrderWithSamples[Trana16SSample]):
    delivery_type: Trana16SDeliveryType
