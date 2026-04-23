from __future__ import annotations

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models import UserActivity, UserProfile


def get_user_profile(db: Session, user_id: str) -> dict:
    profile = db.get(UserProfile, user_id)
    if not profile:
        return {}
    return {
        "plan_tier": profile.plan_tier,
        "company": profile.company,
        "notes": profile.notes,
    }


def get_recent_user_activity(db: Session, user_id: str, limit: int = 5) -> dict:
    rows = db.scalars(
        select(UserActivity)
        .where(UserActivity.user_id == user_id)
        .order_by(desc(UserActivity.created_at))
        .limit(limit)
    ).all()
    return {
        "items": [
            {
                "activity_type": row.activity_type,
                "description": row.description,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ]
    }
