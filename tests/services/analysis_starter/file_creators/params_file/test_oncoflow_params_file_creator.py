from unittest.mock import create_autospec

from cg.store.models import Sample


def test_create_tumor_normal_success():

    # GIVEN a tumor normal case
    normal_sample: Sample = create_autospec(Sample, is_tumour=False)

    # GIVEN some workflow parameters

    # WHEN creating the Oncoflow params file

    # THEN the case params file was created with the expected values
