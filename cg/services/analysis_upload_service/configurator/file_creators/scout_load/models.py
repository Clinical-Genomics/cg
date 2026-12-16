"""Pydantic model of the Scout case load config.

Mirrors https://clinical-genomics.github.io/scout/admin-guide/load-config/
"""

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator

from cg.constants.constants import GenomeBuild, SexOptions, StatusOptions
from cg.constants.scout import ScoutAnalysisType, UploadTrack

# No cg enum for this one, and cg never sets it
ScoutCaseStatus = Literal["prioritized", "inactive", "ignored", "active", "solved", "archived"]


class ScoutLoadConfigModel(BaseModel):
    """Shared config for all load config models. Dump with exclude_none=True.

    Unknown keys are rejected so that a misspelled Scout key, e.g. from the UploadKeys table,
    fails instead of being dropped silently.

    Enums are stored as their plain values: yaml.dump writes a StrEnum as a Python object tag,
    which Scout cannot read.
    """

    model_config = ConfigDict(
        extra="forbid", populate_by_name=True, use_enum_values=True, validate_assignment=True
    )

    @field_validator("*", mode="before")
    @classmethod
    def use_enum_value(cls, value: Any) -> Any:
        """Store enums passed to plain str fields, e.g. RelationshipStatus, as their value."""
        return value.value if isinstance(value, Enum) else value


class CaseImage(ScoutLoadConfigModel):
    title: str
    description: str
    path: str
    width: int | None = None
    height: int | None = None


class StrVariantImage(CaseImage):
    str_repid: str


class CustomImages(ScoutLoadConfigModel):
    case_images: dict[str, list[CaseImage]] | None = Field(
        default=None, validation_alias=AliasChoices("case_images", "case")
    )
    str_variants_images: list[StrVariantImage] | None = Field(
        default=None, validation_alias=AliasChoices("str_variants_images", "str")
    )


class OmicsFiles(ScoutLoadConfigModel):
    fraser: str | None = None
    outrider: str | None = None
    methbat: str | None = None


class ChromographImages(ScoutLoadConfigModel):
    autozygous: str | None = None
    coverage: str | None = None
    upd_regions: str | None = None
    upd_sites: str | None = None


class Reviewer(ScoutLoadConfigModel):
    alignment: str | None = None
    alignment_index: str | None = None
    trgt: bool | None = None
    vcf: str | None = None
    catalog: str | None = None
    reference: str | None = None


class ScoutLoadSample(ScoutLoadConfigModel):
    # Mandatory
    sample_id: str
    phenotype: StatusOptions
    sex: SexOptions

    # Optional
    alignment_path: str | None = None
    analysis_type: ScoutAnalysisType | None = None
    assembly_alignment_path: str | None = None
    capture_kit: str | None = None
    chromograph_images: ChromographImages | None = None
    confirmed_parent: bool | None = None
    d4_path: str | None = None
    father: str | int | None = None  # sample_id or 0
    mother: str | int | None = None  # sample_id or 0
    hrd: int | None = None
    is_sma: bool | None = None
    is_sma_carrier: bool | None = None
    minor_allele_frequency_wig: str | None = None
    mitodel: str | None = None
    msi: int | None = Field(default=None, ge=0, le=60)
    mt_bam: str | None = None
    omics_sample_id: str | None = None
    paraphase_alignment_path: str | None = None
    phase_blocks: str | None = None
    reviewer: Reviewer | None = None
    rhocall_bed: str | None = None
    rhocall_wig: str | None = None
    rna_alignment_path: str | None = None
    rna_coverage_bigwig: str | None = None
    sample_name: str | None = None
    smn1_cn: int | None = None
    smn2_cn: int | None = None
    smn2delta78_cn: int | None = None
    splice_junctions_bed: str | None = None
    subject_id: str | None = None
    tiddit_coverage_wig: str | None = Field(
        default=None, validation_alias=AliasChoices("tiddit_coverage_wig", "coverage_wig")
    )
    tissue_type: str | None = None
    tmb: int | None = Field(default=None, ge=0, le=1000)
    tumor_purity: float | None = None  # Scout docs say 0.1-1.0, LIMS gives a percentage
    tumor_type: str | None = None
    upd_regions_bed: str | None = None
    upd_sites_bed: str | None = None
    vcf2cytosure: str | None = None


class ScoutLoadConfig(ScoutLoadConfigModel):
    # Mandatory
    owner: str
    family: str
    samples: list[ScoutLoadSample] = Field(min_length=1)

    # Optional; Scout defaults analysis_date to upload time if missing
    analysis_date: datetime | None = None
    cnv_report: str | None = None
    cohorts: list[str] | None = None
    collaborators: list[str] | None = None
    coverage_qc_report: str | None = None
    custom_images: CustomImages | None = None
    default_gene_panels: list[str] | None = None
    delivery_report: str | None = None
    exe_ver: str | None = None
    family_name: str | None = None
    gene_fusion_report: str | None = None
    gene_fusion_report_research: str | None = None
    gene_panels: list[str] | None = None
    human_genome_build: GenomeBuild | None = None
    lims_id: str | None = None
    madeline: str | None = None
    multiqc: str | None = None
    multiqc_rna: str | None = None
    omics_files: OmicsFiles | None = None
    paraphrase: str | None = None
    peddy_check: str | None = None
    peddy_ped: str | None = None
    peddy_sex: str | None = None
    phenotype_terms: list[str] | None = None
    rank_model_url: str | None = None
    rank_model_version: str | None = None
    rank_score_threshold: float | None = None
    reference_info: str | None = None
    rna_delivery_report: str | None = None
    rna_human_genome_build: GenomeBuild | None = None
    RNAfusion_inspector: str | None = None
    RNAfusion_inspector_research: str | None = None
    RNAfusion_report: str | None = None
    RNAfusion_report_research: str | None = None
    saltshaker_report: str | None = None
    smn_tsv: str | None = None
    somalier_ancestry: str | None = None
    somalier_pairs: str | None = None
    somalier_samples: str | None = None
    status: ScoutCaseStatus | None = None
    sv_rank_model_url: str | None = None
    sv_rank_model_version: str | None = None
    synopsis: str | None = None
    track: UploadTrack | None = None
    vcf_cancer: str | None = None
    vcf_cancer_research: str | None = None
    vcf_snv: str | None = None
    vcf_snv_research: str | None = None
    vcf_sv: str | None = None
    vcf_sv_research: str | None = None
