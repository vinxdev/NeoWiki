import os
from dotenv import load_dotenv
load_dotenv()  # must run before core imports so env vars are available
from datetime import datetime, timezone
from fastapi import FastAPI, BackgroundTasks, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from core.git_manager import clone_or_pull
from core.db import update_project_status, create_sync_record, complete_sync_record


app = FastAPI(title="CodeWiki Worker")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


WORKER_SECRET = os.environ.get("WORKER_SECRET", "")

class SyncRequest(BaseModel):
    project_id: str
    backend_url: str | None = None
    frontend_url: str | None = None


async def run_sync(project_id: str, backend_url: str | None, frontend_url: str | None):
    sync_id = await create_sync_record(project_id)
    try:
        await update_project_status(project_id, "cloning")

        errors = []
        if backend_url:
            ok, msg = clone_or_pull(project_id, "backend", backend_url)
            if not ok:
                errors.append(f"backend: {msg}")

        if frontend_url:
            ok, msg = clone_or_pull(project_id, "frontend", frontend_url)
            if not ok:
                errors.append(f"frontend: {msg}")

        if errors:
            await update_project_status(project_id, "error")
            await complete_sync_record(sync_id, "error", "; ".join(errors))
        else:
            await update_project_status(
                project_id, "ready",
                datetime.now(timezone.utc).isoformat()
            )
            await complete_sync_record(sync_id, "success", "Cloned successfully")

    except Exception as e:
        await update_project_status(project_id, "error")
        await complete_sync_record(sync_id, "error", str(e))


@app.post("/sync")
async def sync(
    req: SyncRequest,
    background_tasks: BackgroundTasks,
    authorization: str = Header(default=""),
):
    if WORKER_SECRET and authorization != f"Bearer {WORKER_SECRET}":
        raise HTTPException(status_code=401, detail="Unauthorized")

    background_tasks.add_task(run_sync, req.project_id, req.backend_url, req.frontend_url)
    return {"status": "accepted", "project_id": req.project_id}


@app.get("/")
def health():
    return {"status": "ok"}
