"""Private scheduled reconciliation endpoint for n8n."""

import secrets

from fastapi import FastAPI, Header, HTTPException

from shared.config import Settings
from sync.reconcile import run

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.post("/reconcile")
def reconcile(authorization: str = Header(default="")):
    token = Settings().reconciliation_token
    if (
        not token
        or not token.get_secret_value().strip()
        or not secrets.compare_digest(
            authorization.encode(), ("Bearer " + token.get_secret_value()).encode()
        )
    ):
        raise HTTPException(401)
    return run()
