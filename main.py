import os
from pathlib import Path
import httpx
from fastapi import Depends
from fastapi.responses import FileResponse
from typing import Literal
from fastapi import FastAPI, HTTPException, status
from app.auth import create_access_token
from app.core.config import settings
from app.api import enforce, telemetry
import logging

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

app = FastAPI(
    title=settings.APP_NAME,
    description="Sovereign Enforcement Agent - Wired into BHIV Stack",
    version="1.0.0"
)

app.include_router(telemetry.router, tags=["Telemetry"])
app.include_router(enforce.router, tags=["Enforcement"])


@app.get("/suite", include_in_schema=False)
def suite():
    return FileResponse(Path(__file__).with_name("suite.html"), headers={
        "Cache-Control": "no-store", "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
    })


@app.post("/suite/sandbox", dependencies=[Depends(telemetry.authenticate)])
async def sandbox(action: Literal["preview", "write"]):
    secret = os.getenv("SUITE_CORE_SECRET")
    if not secret or settings.INSIGHT_CLIENT_ID != "suite-sandbox":
        raise HTTPException(503, "Sandbox disabled")
    try:
        async with httpx.AsyncClient(timeout=6, trust_env=False) as client:
            grant = await client.post(os.environ["SUITE_CORE_URL"] + "/auth/issue",
                                      json={"client_id": "suite-sandbox", "client_secret": secret})
            grant.raise_for_status()
            token = grant.json()["access_token"]
            result = await client.post(os.environ["SUITE_BRIDGE_URL"] + "/enforce",
                                       headers={"Authorization": "Bearer " + token},
                                       json={"resource": "synthetic", "action": action})
            if result.status_code == 403:
                raise HTTPException(403, "Bridge denied request")
            result.raise_for_status()
            receipt = result.json()
            if receipt["executed"] is False:
                return {"decision_id": receipt["decision_id"], "executed": False}
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        pass
    raise HTTPException(503, "Core or Bridge unavailable, or persistence unconfirmed")


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": settings.APP_NAME
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
