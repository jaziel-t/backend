from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models import Review, Project
from schemas import ReviewCreate, ReviewUpdate, ReviewOut

router = APIRouter(prefix="/api/reviews", tags=["复盘"])


@router.get("", response_model=list[ReviewOut])
def list_reviews(
    review_type: str | None = Query(None, description="按类型筛：每日 / 每周"),
    db: Session = Depends(get_db),
):
    query = db.query(Review)
    if review_type:
        query = query.filter(Review.review_type == review_type)
    return query.order_by(Review.period_date.desc(), Review.created_at.desc()).all()


@router.get("/{review_id}", response_model=ReviewOut)
def get_review(review_id: str, db: Session = Depends(get_db)):
    review = db.query(Review).filter(Review.id == review_id).first()
    if not review:
        raise HTTPException(status_code=404, detail="复盘不存在")
    return review


def _validate_project(db: Session, project_id):
    if project_id and not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=422, detail="关联的项目不存在")


@router.post("", response_model=ReviewOut, status_code=201)
def create_review(data: ReviewCreate, db: Session = Depends(get_db)):
    _validate_project(db, data.project_id)
    review = Review(**data.model_dump())
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


@router.put("/{review_id}", response_model=ReviewOut)
def update_review(review_id: str, data: ReviewUpdate, db: Session = Depends(get_db)):
    review = db.query(Review).filter(Review.id == review_id).first()
    if not review:
        raise HTTPException(status_code=404, detail="复盘不存在")
    payload = data.model_dump(exclude_unset=True)
    if "project_id" in payload:
        _validate_project(db, payload["project_id"])
    for key, value in payload.items():
        setattr(review, key, value)
    db.commit()
    db.refresh(review)
    return review


@router.delete("/{review_id}", status_code=204)
def delete_review(review_id: str, db: Session = Depends(get_db)):
    review = db.query(Review).filter(Review.id == review_id).first()
    if not review:
        raise HTTPException(status_code=404, detail="复盘不存在")
    db.delete(review)
    db.commit()
