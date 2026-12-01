from fastapi import APIRouter, Depends, Request

from .auth import require_admin, protect_write

from ..api import synthetic_reviews as demo

from ..api.review_schemas import (
    ReviewList,
    ReviewDetail,
    ReviewHistory,
    ReviewUpdate,
    ReviewPatch
)

router = APIRouter(
    prefix="/api/admin/reviews",
    tags=["Admin Reviews"],
    dependencies=[Depends(require_admin)]
)


@router.get("", response_model=ReviewList)
async def get_reviews(request: Request):
    return await demo.reviews(request)


@router.get("/{review_id}", response_model=ReviewDetail)
async def get_review(review_id: str, request: Request):
    return await demo.review_detail(review_id, request)


@router.get("/{review_id}/history", response_model=ReviewHistory)
async def get_history(review_id: str, request: Request):
    return await demo.review_history(review_id, request)


@router.patch("/{review_id}", response_model=ReviewUpdate)
def update_review(
    review_id: str,
    body: ReviewPatch,
    request: Request
):
    protect_write(request)

    return demo.patch_review(review_id, body, request)
