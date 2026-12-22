from typing import TypeAlias

from cg.services.orders.validation.order_types.fluffy.models.order import FluffyOrder
from cg.services.orders.validation.order_types.metagenome.models.order import MetagenomeOrder
from cg.services.orders.validation.order_types.microbial_fastq.models.order import (
    MicrobialFastqOrder,
)
from cg.services.orders.validation.order_types.microsalt.models.order import MicrosaltOrder
from cg.services.orders.validation.order_types.mutant.models.order import MutantOrder
from cg.services.orders.validation.order_types.rml.models.order import RMLOrder
from cg.services.orders.validation.order_types.taxprofiler.models.order import TaxprofilerOrder
from cg.services.orders.validation.order_types.trana.models.order import TranaOrder

OrderWithIndexedSamples: TypeAlias = FluffyOrder | RMLOrder
OrderWithControlSamples: TypeAlias = (
    MetagenomeOrder
    | MicrobialFastqOrder
    | MicrosaltOrder
    | MutantOrder
    | TaxprofilerOrder
    | TranaOrder
)
