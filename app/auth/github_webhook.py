import hashlib
import hmac
import os

from dotenv import load_dotenv
from fastapi import Header, HTTPException, Request, status

load_dotenv()

GITHUB_WEBHOOK_SECRET = os.getenv("GITHUB_WEBHOOK_SECRET")

if not GITHUB_WEBHOOK_SECRET or len(GITHUB_WEBHOOK_SECRET) < 32:
    raise RuntimeError(
        "A secure GITHUB_WEBHOOK_SECRET must be configured."
    )


async def verify_github_webhook(
    request: Request,
    signature: str | None = Header(
        default=None,
        alias="X-Hub-Signature-256",
    ),
) -> None:
    if not signature or not signature.startswith("sha256="):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid webhook signature.",
        )

    body = await request.body()

    expected_signature = "sha256=" + hmac.new(
        GITHUB_WEBHOOK_SECRET.encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(signature, expected_signature):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature.",
        )