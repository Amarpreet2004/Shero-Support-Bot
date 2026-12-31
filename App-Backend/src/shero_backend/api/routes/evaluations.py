"""Admin-only evaluation and saved-report endpoints."""
import json
import logging
import subprocess
import sys
import threading
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from shero_backend.api.routes.admin import current_admin
from shero_backend.api.routes.auth import AuthContext
from shero_backend.rag_eval.runner import REPORTS_DIR

router = APIRouter(prefix="/admin/evaluations", tags=["admin evaluations"])
_run_lock = threading.Lock()
logger = logging.getLogger(__name__)


class EvaluationRequest(BaseModel):
    kind: Literal["offline", "live", "expanded"] = "offline"


def _reports():
    if not REPORTS_DIR.is_dir():
        return []
    reports = []
    for path in sorted(REPORTS_DIR.glob("dashboard_report_*.json"), reverse=True):
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            reports.append({"filename": path.name, "report": data})
    return reports


@router.post("/run")
def run_evaluation(request: EvaluationRequest, auth: Annotated[AuthContext, Depends(current_admin)]):
    if not _run_lock.acquire(blocking=False):
        raise HTTPException(409, "An evaluation is already running")
    try:
        try:
            completed = subprocess.run(
                [sys.executable, "-m", "shero_backend.rag_eval.runner", "--kind", request.kind],
                capture_output=True, text=True, timeout=3600, check=False,
            )
        except subprocess.TimeoutExpired:
            raise HTTPException(504, "Evaluation timed out") from None
        if completed.returncode != 0:
            logger.error("Evaluation failed (%s): %s", request.kind, completed.stderr[-4000:])
            raise HTTPException(500, "Evaluation failed; check the backend logs and prerequisites")
        lines = completed.stdout.strip().splitlines()
        if not lines:
            raise HTTPException(500, "Evaluation completed without a report filename")
        filename = lines[-1]
        match = next((item for item in _reports() if item["filename"] == filename), None)
        if match is None:
            raise HTTPException(500, "Evaluation completed without a readable report")
        return match
    finally:
        _run_lock.release()


@router.get("/reports")
def list_reports(auth: Annotated[AuthContext, Depends(current_admin)]):
    return _reports()


@router.get("/reports/latest")
def latest_report(auth: Annotated[AuthContext, Depends(current_admin)]):
    reports = _reports()
    if not reports:
        raise HTTPException(404, "No evaluation reports found")
    return reports[0]
