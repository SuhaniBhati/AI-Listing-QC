"""Repository for Finding and Review CRUD operations."""

from __future__ import annotations

from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.finding import Finding
from app.models.review import Review
from app.schemas.finding import FindingCreate


class FindingRepository:
    def create_many(self, db: Session, findings: list[FindingCreate]) -> list[Finding]:
        objs = []
        for fc in findings:
            obj = Finding(
                finding_id=fc.finding_id,
                listing_id=fc.listing_id,
                category=fc.category.value if hasattr(fc.category, 'value') else fc.category,
                severity=fc.severity.value if hasattr(fc.severity, 'value') else fc.severity,
                listing_location=fc.listing_location.model_dump(),
                evidence=[e.model_dump() for e in fc.evidence],
                explanation=fc.explanation,
                suggested_fix=fc.suggested_fix,
                confidence_score=fc.confidence_score,
                detected_by=fc.detected_by,
                review_status=fc.review_status.value if hasattr(fc.review_status, 'value') else fc.review_status,
            )
            objs.append(obj)
        db.add_all(objs)
        db.commit()
        for obj in objs:
            db.refresh(obj)
        return objs

    def get_by_finding_id(self, db: Session, finding_id: str) -> Finding | None:
        return db.query(Finding).filter(Finding.finding_id == finding_id).first()

    def get_by_listing_id(
        self,
        db: Session,
        listing_id: str,
        category: str | None = None,
        severity: str | None = None,
        review_status: str | None = None,
        is_verified: bool | None = None,
    ) -> list[Finding]:
        q = db.query(Finding).filter(Finding.listing_id == listing_id)
        if category:
            q = q.filter(Finding.category == category)
        if severity:
            q = q.filter(Finding.severity == severity)
        if review_status:
            q = q.filter(Finding.review_status == review_status)
        if is_verified is not None:
            q = q.filter(Finding.is_verified == is_verified)
        return q.order_by(Finding.created_at.asc()).all()

    def update_verification(
        self, db: Session, finding: Finding, is_verified: bool, notes: str | None
    ) -> Finding:
        finding.is_verified = is_verified
        finding.verification_notes = notes
        db.commit()
        db.refresh(finding)
        return finding

    def update_review_status(self, db: Session, finding: Finding, status: str) -> Finding:
        finding.review_status = status
        db.commit()
        db.refresh(finding)
        return finding

    def add_review(
        self, db: Session, finding_id: str, decision: str, comment: str | None, reviewer: str | None
    ) -> Review:
        review = Review(
            finding_id=finding_id,
            decision=decision,
            comment=comment,
            reviewer=reviewer or "human",
        )
        db.add(review)
        db.commit()
        db.refresh(review)
        return review


finding_repository = FindingRepository()
