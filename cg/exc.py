"""
Cg Exceptions.
"""


class CgError(Exception):
    """
    Base exception for the package.
    """

    def __init__(self, message: str = ""):
        super().__init__(message)


class AnalysisDoesNotExistError(CgError):
    """
    Exception raised when an analysis does not exist.
    """


class AnalysisUploadError(CgError):
    """
    Error related to trying to upload analysis data.
    """


class AnalysisAlreadyUploadedError(CgError):
    """
    Error related to trying to upload an already (or in the process) uploaded analysis.
    """


class AnalysisNotReadyError(CgError):
    """
    Exception raised when some FASTQ file are missing when starting an analysis.
    """


class AnalysisAlreadyCompletedError(CgError):
    """
    Exception raised when the latest analysis is already completed.
    """


class AnalysisNotCompletedError(CgError):
    """
    Exception raised when an analysis has not completed.
    """


class AnalysisAlreadyStoredError(CgError):
    """
    Exception raised when trying to store an analysis already stored in StatusDB.
    """


class AnalysisRunningError(CgError):
    """
    Exception raised when trying to start a case which is running in Trailblazer.
    """


class BedVersionNotFoundError(CgError):
    """
    Exception raised when a bed version is not found.
    """


class BundleAlreadyAddedError(CgError):
    """
    Exception raised when a bundle has already been added to Housekeeper.
    """


class CaseNotFoundError(CgError):
    """
    Exception raised when a case is not found.
    """


class CgDataError(CgError):
    """
    Error related to missing or incomplete data in Status DB.
    """


class SampleNotFoundError(CgDataError):
    """
    Exception raised when a sample is not found.
    """


class IlluminaCleanRunError(CgError):
    """
    Exception raised when the cleaning of an Illumina run failed.
    """


class DsmcAlreadyRunningError(CgError):
    """Raised when there is already a DCms process running on the system."""


class DecompressionCouldNotStartError(CgError):
    """Raised when decompression could not be started."""


class DeliveryReportError(CgError):
    """
    Exception related to delivery report creation.
    """


class DownsampleFailedError(CgError):
    """Exception related to downsampling of samples."""


class EmailNotSentError(CgError):
    """Raised when email not sent."""


class FlowCellError(CgError):
    """Raised when there is a problem with a flow cell."""


class AuthorisationError(CgError):
    """Raised when a forbidden transaction is attempted by an external user."""


class IlluminaRunsNeededError(CgError):
    """Raised when fetching flow cells still needed to start analysis."""


class IlluminaRunEncryptionError(CgError):
    """Raised when there is a problem with encrypting a flow cell."""


class IlluminaRunAlreadyBackedUpError(CgError):
    """Raised when a flow cell is already backed-up."""


class PacbioSequencingRunAlreadyExistsError(CgError):
    """Raised when a PacBio sequencing run already exists."""


class PacbioSequencingRunNotFoundError(CgError):
    """Raised when a PacBio sequencing run is not found."""


class HousekeeperFileMissingError(CgError):
    """
    Exception raised when a file is missing in Housekeeper.
    """

    def __init__(self, message: str = "", errors=None):
        super().__init__(message)
        self.errors = errors


class HousekeeperBundleVersionMissingError(CgError):
    """
    Exception raised when bundle version is missing in Housekeeper.
    """


class HousekeeperArchiveMissingError(CgError):
    """
    Exception raised when an archive is missing in Housekeeper.
    """


class HousekeeperStoreError(CgError):
    """
    Exception raised when a deliverable file is malformed in Housekeeper.
    """


class LimsDataError(CgError):
    """
    Error related to missing/incomplete data in LIMS.
    """


class MissingAnalysisRunDirectory(CgError):
    """
    Error related to missing analysis.
    """


class MissingUploadKeysError(CgError):
    """
    Error raised when no upload keys are found.
    """


class OrderError(CgError):
    """
    Exception related to orders.
    """


class OrderFormError(CgError):
    """
    Exception related to the order form.
    """


class PedigreeConfigError(CgError):
    """
    Raised when MIP pedigree config validation fails.
    """

    def __init__(self, message: str = "", errors=None):
        super().__init__(message)
        self.errors = errors


class RunParametersError(CgError):
    """Raised when something is wrong with the run parameters file."""


class SampleSheetContentError(CgError):
    """Raised when something is wrong with the sample sheet content."""


class SampleSheetFormatError(CgError):
    """Raised when something is wrong with the sample sheet format."""


class ScoutUploadError(CgError):
    """Raised when uploading to Scout fails."""


class ScoutExportError(CgError):
    """Raised when exporting from Scout fails."""


class StatinaAPIHTTPError(CgError):
    """Raised when Statina REST API response code is not 200."""


class TicketCreationError(CgError):
    """
    Exception related to ticket creation.
    """


class TrailblazerAPIHTTPError(CgError):
    """Raised when Trailblazer REST API response code is not 2XX/3XX."""


class TrailblazerAnalysisDeliveryError(TrailblazerAPIHTTPError):
    """Raised when marking analyses as delivered in Trailblazer fails."""


class TrailblazerFailedToGetAnalysesError(TrailblazerAPIHTTPError):
    """Raised when Trailblazer API fails to get analyses."""


class TrailblazerAnalysisNotFound(CgError):
    """Raised when a Trailblazer analysis is not found."""


class ValidationError(CgError):
    """
    Exception related to delivery report validation.
    """


class LoqusdbError(CgError):
    """Exception related to the Loqusdb app."""


class LoqusdbUploadCaseError(LoqusdbError):
    """Exception raised when a case could not be uploaded to Loqusdb."""


class LoqusdbDeleteCaseError(LoqusdbError):
    """Exception raised when a case cannot be deleted from Loqusdb."""


class LoqusdbDuplicateRecordError(LoqusdbError):
    """Exception related to duplicate records in Loqusdb."""


class PdcError(CgError):
    """Exception raised when PDC API interaction errors."""


class PdcNoFilesMatchingSearchError(PdcError):
    """Exception raised when PDC API returns no files matching the search criteria."""


class DdnDataflowAuthenticationError(CgError):
    """Exception raised when the DDN Dataflow authentication fails."""


class DdnDataflowDeleteFileError(CgError):
    """Exception raised when the deletion via DDN Dataflow fails."""


class MissingFilesError(CgError):
    """Exception raised when there are missing files."""


class SampleFilesCurrentlyArchivingError(CgError):
    """Exception raised when not all of the sample files have finished archiving."""


class MetricsQCError(CgError):
    """Exception raised when QC metrics are not met."""


class MissingMetrics(CgError):
    """Exception raised when mandatory metrics are missing."""


class ArchiveJobFailedError(CgError):
    """Exception raised when an archival or retrieval job has failed."""


class XMLError(CgError):
    """Exception raised when something is wrong with the content of an XML file."""


class OrderNotFoundError(CgError):
    """Exception raised when an order is not found."""


class OrderMismatchError(CgError):
    """Exception raised when cases expected to belong to the same order are not part of the same order."""


class OrderNotDeliverableError(CgError):
    """Exception raised when no analysis is ready for delivery for an order."""


class OverrideCyclesError(CgError):
    """Exception raised when the override cycles are not correct."""


class Chanjo2APIClientError(CgError):
    """Exception related to the Chanjo2 API client."""


class Chanjo2RequestError(Chanjo2APIClientError):
    """Exception raised when a request to the Chanjo2 API client fails."""


class Chanjo2ResponseError(Chanjo2APIClientError):
    """Exception raised when the response from Chanjo2 API client fails validation."""


class CaseNotConfiguredError(CgError):
    """Exception raised when a case is being run without a configuration."""


class CaseWorkflowMismatchError(CgError):
    """
    Exception raised when a case is being run with a workflow different from the one specified
    for it in the database.
    """


class MissingConfigFilesError(CgError):
    """Exception raised when a case is being run with missing configuration files."""


class SeqeraError(CgError):
    """Exception raised when receiving an unexpected response from Seqera platform"""


class MultipleCaptureKitsError(CgError):
    """Exception raised when multiple capture kits are found where only one is expected."""


class ApplicationDoesNotHaveHiFiYieldError(CgError):
    """Exception raised when application does not have HiFi yield set."""


class MissingLimsUdfError(CgError):
    """Exception raised when the UDF of a genologics LIMS object can not be read."""


class LimsWorkflowRoutingError(CgError):
    """Exception raised when failing to route LIMS artifacts to a specified workflow."""


class ApplicationTagNotFoundError(CgError):
    """
    Exception raised when an application is not found.
    """


class MultipleAnalysesToDeliverError(CgError):
    """Exception raised when multiple analyses are ready for delivery for a case."""


class FreshdeskError(CgError):
    """General exception raised when something in Freshdesk fails."""


class FreshdeskDeliveryMessageError(FreshdeskError):
    """Exception raised when sending the delivery message in Freshdesk fails."""


class FreshdeskGetTicketError(FreshdeskError):
    """Exception raised when something went wrong when getting a Freshdesk ticket."""


class FreshdeskUpdateTicketError(FreshdeskError):
    """Exception raised when updating a ticket in Freshdesk fails."""


class CustomerNotFoundError(CgError):
    """Exception raised when a customer is not found in StatusDB"""


class ExternalSampleNotFoundError(CgError):
    """Exception raised when an external sample is not found in StatusDB"""


class SubjectIdMissingError(OrderFormError):
    """Exception raised when the subject_id is missing in the order form"""


class MissingNegativeControlError(CgError):
    """Exception raised when a case is missing a negative control"""


class MultipleNegativeControlsError(CgError):
    """Exception raised when a case has multiple a negative control"""


class MissingMultiqcSectionError(CgError):
    """Exception raised when a section is missing from a MultiQC data file"""


class MandatoryFileMissingError(CgError):
    """Exception raised when mandatory file is missing"""
