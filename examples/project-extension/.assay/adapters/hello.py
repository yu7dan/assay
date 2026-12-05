"""A project adapter that never imports assay internals.

The only assay surface used here is the injected ``api``: schema and read-only
JSON access. ``assay ext list`` can inspect this file without running it; after
trust, ``create(api)`` and the canonical ``score(batch, evaluate)`` produce a
UID -> weight map from the example input.
"""

API = None


def create(api):
    global API
    if api.schema != "assay.ext/1":
        raise RuntimeError(f"unsupported extension schema: {api.schema}")
    api.read_json("input/rows.json")
    API = api
    return {
        "name": "hello",
        "description": "Normalise the example miner rows through the injected read-only API.",
        "entry": "score",
        "version": "1",
    }


def score(batch, evaluate):
    if API is None:
        raise RuntimeError("create(api) must run before score()")
    rows = API.read_json("input/rows.json")["rows"]
    total = sum(rows.values())
    if total <= 0:
        return {}
    weights = {}
    for response in batch.responses:
        share = rows.get(str(response.uid))
        weights[response.uid] = evaluate(response) if share is None else share / total
    return weights
