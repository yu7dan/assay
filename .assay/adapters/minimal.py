"""A minimal project adapter extension.

This file is the real example used by ``assay ext list``. It imports nothing
from assay: ``create(api)`` declares the adapter, and ``score`` is the entry
point a future runner calls.
"""


def create(api):
    if api.schema != "assay.ext/1":
        raise RuntimeError(f"unsupported extension schema: {api.schema}")
    return {
        "name": "minimal",
        "description": "Smallest project adapter: pays each response its noisy quality.",
        "entry": "score",
        "version": "1",
    }


def score(batch, evaluate):
    return {response.uid: evaluate(response) for response in batch.responses}
