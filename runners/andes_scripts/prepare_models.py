"""
Generates the ANDES code of the models in models/ into ~/.andes/pycode, next to the built-in models:

    python prepare_models.py

Run it after `andes prepare` (which rewrites the pycode index without these models) and after
editing a model's parameters, variables or equations. Edits to the Python relay logic need no
regeneration.
"""

import logging

import andes

from models import MODEL_FILES, register_models

andes.config_logger(stream_level=logging.INFO)
register_models()

our_models = []
for _, class_names in MODEL_FILES:
    our_models.extend(class_names)

# no_undill=True: don't load the existing code, which fails after a variable of a model was renamed and
# makes ANDES regenerate everything. nomp=True keeps the code generation in this process; the worker
# processes ANDES would start otherwise don't have the models registered
ss = andes.System(no_undill=True)
ss.prepare(models=our_models, nomp=True)
