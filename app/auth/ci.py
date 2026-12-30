import hmac
import os

from dotenv import load_dotenv
from fastapi import Header, HTTPException, status

load_dotenv()

CI_INGEST_TOKEN = os.getenv("CI_INGEST_TOKEN")

if not CI_INGEST_TOKEN or len(CI_INGEST_TOKEN) < 32:
    raise RuntimeError("A secure CI_INGEST_TOKEN must be configured.")


def verify_ci_token(
    x_ci_token: str = Header(..., alias="X-CI-Token"),
) -> None:
    if not hmac.compare_digest(x_ci_token, CI_INGEST_TOKEN):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid CI token.",
        )