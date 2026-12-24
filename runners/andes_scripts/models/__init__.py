"""
ANDES models kept outside the ANDES package, for PSS®E dynamic models ANDES doesn't have
(FRQTPAT, LDSHBL, GGOV1).

ANDES builds only the models listed in `andes.models.file_classes` and imports each file as
`andes.models.<file>`, so `register_models()` puts ours in both places. It has to run before any
ANDES System is created (`andes.load`, `andes.System`). The generated code comes from
`prepare_models.py`.

GGOV1 is written like the governors inside ANDES (`andes/models/governor/tgov1.py`), and its dyr
record is read by ANDES itself, through the entry in our `psse-dyr.yaml`. For a pull request to ANDES,
`ggov1.py` goes into `andes/models/governor/` (with its import in the `__init__.py` there and its name
in the "governor" line of `file_classes`) and the entry replaces the one in `andes/io/psse-dyr.yaml`,
which reads GGOV1 as a TGOV1 with the same droop. The relays need the bus frequency measurements and
the case's machine ids, so they are added by their own functions.
"""

import sys
from pathlib import Path

import andes.io.psse
import andes.models
import yaml

from . import frqtpat, ggov1, ldshbl
from .frqtpat import add_frqtpat_relays
from .ldshbl import add_ldshbl_relays

MODEL_FILES = [
    (frqtpat, ["FRQTPAT"]),  # module, model classes in it
    (ldshbl, ["LDSHBL"]),
    (ggov1, ["GGOV1"]),
]
DYR_RECORDS_FILE = Path(__file__).with_name("psse-dyr.yaml")


class DyrRecordsReader:
    """Stands in for the `yaml` module in ANDES's dyr reader: adds our records to those of ANDES."""

    @staticmethod
    def full_load(file):
        records = yaml.full_load(file)
        with open(DYR_RECORDS_FILE, "r") as our_file:
            records.update(yaml.full_load(our_file))
        return records


def register_models():
    """Makes the models in this folder known to ANDES; a second call does nothing."""
    for module, class_names in MODEL_FILES:
        file_name = module.__name__.split(".")[-1]
        entry = (file_name, class_names)
        if entry in andes.models.file_classes:
            continue
        sys.modules[f"andes.models.{file_name}"] = module
        andes.models.file_classes.append(entry)
    andes.io.psse.yaml = DyrRecordsReader


def find_stale_models(ss):
    """Names of the models in this folder whose generated code is missing or out of date."""
    stale_models = []
    for _, class_names in MODEL_FILES:
        for name in class_names:
            model = ss.models[name]
            if model.calls.md5 != model.get_md5():
                stale_models.append(name)
    return stale_models
