from abc import ABC, abstractmethod
from enum import StrEnum

from cg.store.models import Analysis


class UploadDestination(StrEnum):
    CUSTOMER_INBOX = "customer_inbox"
    DELIVERY_REPORT = "delivery_report"
    GENS = "gens"
    SCOUT = "scout"


class Uploader(ABC):
    """Uploads the results of an analysis to one destination."""

    destination: UploadDestination

    # True if the uploader hands over to an asynchronous job that sets uploaded_at when done.
    sets_uploaded_at: bool = False

    @abstractmethod
    def should_upload(self, analysis: Analysis) -> bool:
        """Return whether the analysis should be uploaded to this destination."""

    @abstractmethod
    def upload(self, analysis: Analysis, re_upload: bool) -> None:
        """Upload the analysis to this destination."""
