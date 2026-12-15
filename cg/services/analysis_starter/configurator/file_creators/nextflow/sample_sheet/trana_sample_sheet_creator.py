from cg.constants.housekeeper_tags import SequencingFileTag
from cg.exc import SampleSheetContentError
from cg.services.analysis_starter.configurator.file_creators.nextflow.sample_sheet.creator import (
    NextflowFastqSampleSheetCreator,
)
from cg.store.models import Case, Sample

HEADERS: list[str] = ["sample", "fastq_1", "fastq_2", "control_type"]


class TranaSampleSheetCreator(NextflowFastqSampleSheetCreator):

    def _get_content(self, case_id: str) -> list[list[str]]:
        case: Case = self.store.get_case_by_internal_id_strict(internal_id=case_id)
        sample_sheet_content: list[list[str]] = [HEADERS]
        for sample in case.samples:
            sample_sheet_content.extend(self._get_sample_sheet_content_per_sample(sample=sample))
        if sample_sheet_content == [HEADERS]:
            raise SampleSheetContentError(f"Sample sheet for case {case_id} is empty.")
        return sample_sheet_content

    def _get_sample_sheet_content_per_sample(self, sample: Sample) -> list[list[str]]:
        content: list[list[str]] = []
        fastq_files: list[str] = self._get_fastq_paths(sample)
        for fastq in fastq_files:
            entry: list[str] = [sample.name, fastq, "", sample.control if sample.control else ""]
            content.append(entry)
        return content

    def _get_fastq_paths(self, sample) -> list[str]:
        fastq_files: list[str] = [
            file.full_path
            for file in self.housekeeper_api.files(
                bundle=sample.internal_id, tags={SequencingFileTag.FASTQ}
            ).all()
        ]
        return fastq_files
