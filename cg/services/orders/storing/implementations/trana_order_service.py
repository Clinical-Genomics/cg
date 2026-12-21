import logging

from cg.constants import DataDelivery, Workflow
from cg.models.orders.sample_base import PriorityEnum
from cg.services.orders.lims_service.service import OrderLimsService
from cg.services.orders.storing.service import StoreOrderService
from cg.services.orders.validation.models.order import Order
from cg.services.orders.validation.order_types.trana.models.order import TranaOrder
from cg.store.models import Customer
from cg.store.models import Order as DbOrder
from cg.store.store import Store

LOG = logging.getLogger(__name__)


class StoreTranaOrderService(StoreOrderService):

    def __init__(self, status_db: Store, lims_service: OrderLimsService):
        self.status_db = status_db
        self.lims = lims_service

    def store_order(self, order: Order) -> dict:
        """Submit a batch of Trana samples."""
        project_data, lims_samples = self.lims.process_lims(
            samples=order.samples,
            customer=order.customer,
            ticket=order._generated_ticket_id,
            order_name=order.name,
            workflow=Workflow.TRANA_16S,
            delivery_type=DataDelivery(order.delivery_type),
            skip_reception_control=order.skip_reception_control,
        )
        self._fill_in_sample_ids(samples=order.samples, lims_samples=lims_samples)
        self._queue_samples_in_workflow(lims_samples)
        new_samples = self.store_order_data_in_status_db(order)
        return {"project": project_data, "records": new_samples}

    def store_order_data_in_status_db(self, order: TranaOrder):
        """Store samples in the StatusDB database."""
        new_samples = []
        customer: Customer = self.status_db.get_customer_by_internal_id_strict(order.customer)
        db_order: DbOrder = self.status_db.add_order(
            customer=customer, name=order.name, ticket_id=order._generated_ticket_id
        )
        # TODO create and add the cases, set priority of the non-control sample
        # TODO create the CaseSamples
        # TODO add the samples
