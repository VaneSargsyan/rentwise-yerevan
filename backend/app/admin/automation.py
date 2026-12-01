from fastapi import APIRouter, Depends, Request

from .auth import require_admin
from ..api import synthetic_workflow as demo

from ..api.workflow_schemas import (
    AttemptList,
    AttemptDetail,
    WorkflowSummary
)

router = APIRouter(
    prefix="/api/admin/automation",
    tags=["Admin Automation"],
    dependencies=[Depends(require_admin)]
)


@router.get("/summary", response_model=WorkflowSummary)
async def get_summary(request: Request):
    return await demo.summary(request)


@router.get("/attempts", response_model=AttemptList)
async def get_attempts(request: Request):
    return await demo.attempts(request)


@router.get(
    "/attempts/{attempt_id}",
    response_model=AttemptDetail
)
async def get_attempt(attempt_id: str, request: Request):
    return await demo.detail(attempt_id, request)
