import os
import httpx
from datetime import datetime, timezone

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_SERVICE_KEY = os.environ["SUPABASE_SERVICE_KEY"]

HEADERS = {
    "apikey": SUPABASE_SERVICE_KEY,
    "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
    "Content-Type": "application/json",
}


async def update_project_status(project_id: str, status: str, last_synced_at: str | None = None):
    data: dict = {"status": status}
    if last_synced_at:
        data["last_synced_at"] = last_synced_at
    async with httpx.AsyncClient() as client:
        await client.patch(
            f"{SUPABASE_URL}/rest/v1/projects?id=eq.{project_id}",
            headers=HEADERS,
            json=data,
        )


async def create_sync_record(project_id: str) -> str:
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{SUPABASE_URL}/rest/v1/sync_history",
            headers={**HEADERS, "Prefer": "return=representation"},
            json={"project_id": project_id, "status": "running"},
        )
        return resp.json()[0]["id"]


async def complete_sync_record(sync_id: str, status: str, message: str):
    async with httpx.AsyncClient() as client:
        await client.patch(
            f"{SUPABASE_URL}/rest/v1/sync_history?id=eq.{sync_id}",
            headers=HEADERS,
            json={
                "status": status,
                "message": message,
                "completed_at": datetime.now(timezone.utc).isoformat(),
            },
        )
