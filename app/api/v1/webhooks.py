from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.auth.github_webhook import verify_github_webhook

router = APIRouter(prefix="/webhooks", tags=["GitHub Webhooks"])


@router.post(
    "/github",
    status_code=status.HTTP_202_ACCEPTED,
)
async def receive_github_webhook(
    request: Request,
    _: None = Depends(verify_github_webhook),
    github_event: str = Header(
        ...,
        alias="X-GitHub-Event",
    ),
    delivery_id: str = Header(
        ...,
        alias="X-GitHub-Delivery",
    ),
):
    try:
        payload = await request.json()
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON payload.",
        )

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Webhook payload must be a JSON object.",
        )

    return {
        "status": "accepted",
        "event": github_event,
        "delivery_id": delivery_id,
    }