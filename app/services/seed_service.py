from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import ChatMessage, ChatSession, Document, User, UserActivity, UserProfile
from app.services.ingestion_service import IngestionService


DEMO_USERS = [
    {
        "name": "Alice Carter",
        "email": "alice@example.com",
        "plan_tier": "pro",
        "company": "Northwind Studio",
        "notes": "Prefers concise summaries and is exploring analytics automation.",
        "documents": [
            {
                "title": "Alice Account Notes",
                "source": "seed",
                "content": (
                    "Alice Carter manages the Northwind Studio account. "
                    "She recently asked for help connecting website analytics to a reporting dashboard. "
                    "Her team cares about weekly traffic summaries and campaign performance."
                ),
            },
            {
                "title": "Alice Product FAQ",
                "source": "seed",
                "content": (
                    "Northwind Studio is currently on the Pro plan. "
                    "Their top priority is onboarding their marketing team. "
                    "They want clear setup instructions and examples."
                ),
            },
        ],
        "activity": [
            ("login", "Logged into the dashboard from Athens."),
            ("report_view", "Viewed the weekly campaign summary report."),
            ("support_request", "Asked how to export analytics data."),
        ],
    },
    {
        "name": "Bob Nguyen",
        "email": "bob@example.com",
        "plan_tier": "starter",
        "company": "Harbor Health",
        "notes": "Interested in billing information and internal documentation search.",
        "documents": [
            {
                "title": "Bob Workspace Summary",
                "source": "seed",
                "content": (
                    "Bob Nguyen works at Harbor Health. "
                    "He is evaluating whether the Starter plan covers his internal documentation use case. "
                    "He often asks about billing cycles and user seat limits."
                ),
            },
            {
                "title": "Bob Billing FAQ",
                "source": "seed",
                "content": (
                    "Harbor Health is billed monthly on the Starter plan. "
                    "Starter includes a limited number of seats. "
                    "Bob's renewal window is at the end of each calendar month."
                ),
            },
        ],
        "activity": [
            ("billing_page", "Opened the billing page to review monthly charges."),
            ("doc_search", "Searched for seat limit documentation."),
            ("invite_user", "Attempted to invite a new teammate."),
        ],
    },
]


class SeedService:
    def __init__(self, db: Session, ingestion_service: IngestionService) -> None:
        self.db = db
        self.ingestion_service = ingestion_service

    def reset_and_seed(self) -> tuple[int, int]:
        self.db.execute(delete(ChatMessage))
        self.db.execute(delete(ChatSession))
        self.db.execute(delete(Document))
        self.db.execute(delete(UserActivity))
        self.db.execute(delete(UserProfile))
        self.db.execute(delete(User))
        self.db.flush()

        users_created = 0
        docs_indexed = 0

        for item in DEMO_USERS:
            user = User(name=item["name"], email=item["email"])
            self.db.add(user)
            self.db.flush()
            users_created += 1

            self.db.add(
                UserProfile(
                    user_id=user.id,
                    plan_tier=item["plan_tier"],
                    company=item["company"],
                    notes=item["notes"],
                )
            )

            for activity_type, description in item["activity"]:
                self.db.add(
                    UserActivity(
                        user_id=user.id,
                        activity_type=activity_type,
                        description=description,
                    )
                )

            for document_data in item["documents"]:
                self.ingestion_service.ingest_text(
                    user_id=user.id,
                    title=document_data["title"],
                    content=document_data["content"],
                    source=document_data["source"],
                )
                docs_indexed += 1

        self.db.flush()
        return users_created, docs_indexed

    def list_users(self) -> list[User]:
        return list(self.db.scalars(select(User).order_by(User.email)).all())
