import random
import sys
from datetime import timedelta
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.db.types import utcnow
from app.models.client import AccessRequest, Client, Department
from app.models.mail import EmailLog
from app.models.user import User
from app.services import profile_service, stats_service


random.seed(7)
PW = "Demo1234"

DEPTS = {
    "Sales": [
        "Quote request for 200 licences",
        "Demo booking for next week",
        "Price list please",
        "Bulk order enquiry",
        "Thanks, deal closed!",
        "Your pricing is too high, we may leave",
    ],
    "HR": [
        "Application for Backend Developer",
        "Leave request for 3 days",
        "Payslip not received",
        "Resume attached",
        "Thank you for the offer letter",
        "Complaint about workplace behaviour",
    ],
    "Finance": [
        "Invoice #4821 overdue",
        "Payment received confirmation",
        "GST certificate needed",
        "Refund not received",
        "Tax audit notice",
        "Statement of account",
    ],
    "Support": [
        "Server down, orders failing",
        "How do I reset my password?",
        "Great service, thank you",
        "Bug in the report page",
        "Feature request: dark mode",
        "App keeps crashing, very disappointed",
    ],
}

NEG = [
    "overdue",
    "too high",
    "Complaint",
    "disappointed",
    "down",
    "not received",
    "Refund",
    "notice",
    "crashing",
]
POS = [
    "Thanks",
    "Thank you",
    "Great",
    "closed",
    "received confirmation",
]


def mk_user(db, name, email, role, client_id=None, dept_id=None):
    user = db.query(User).filter(User.email == email).first()
    if user:
        return user

    user = User(
        name=name,
        email=email,
        password_hash=hash_password(PW),
        role=role,
        client_id=client_id,
        department_id=dept_id,
        is_verified=True,
        tutorial_seen=True,
    )
    db.add(user)
    db.flush()
    return user


def main():
    if settings.ENV.lower() != "dev":
        raise SystemExit("Refusing to seed demo data unless ENV=dev")

    db = SessionLocal()
    try:
        existing = db.query(Client).filter(
            Client.main_mail == "demo.main@example.com"
        ).first()
        if existing:
            print("Demo data already exists")
            return

        client = Client(
            company_name="Demo Traders",
            main_mail="demo.main@example.com",
            general_mail="demo.general@example.com",
            status="Active",
            mail_provider=None,
            mail_token_enc=None,
            timezone="Asia/Kolkata",
        )
        db.add(client)
        db.flush()

        head = mk_user(
            db,
            "Demo Head",
            "demo.main@example.com",
            "ClientHead",
            client.id,
        )
        client.head_user_id = head.id

        profile = profile_service.create_version(
            db,
            client.id,
            head.id,
            profile_service.default_profile(),
        )
        levels = {level.rank_order: level for level in profile.levels}

        departments = {}
        for name in DEPTS:
            department = Department(
                client_id=client.id,
                name=name,
                dept_mail=f"demo.{name.lower()}@example.com",
                description=f"{name} related mails",
            )
            db.add(department)
            db.flush()

            department_head = mk_user(
                db,
                f"{name} Head",
                f"{name.lower()}.head@example.com",
                "DeptHead",
                client.id,
                department.id,
            )
            department.head_user_id = department_head.id
            departments[name] = department

        db.add(AccessRequest(client_id=client.id, status="Active"))
        db.commit()

        now = utcnow()
        for i in range(420):
            department_name = random.choice(list(DEPTS))
            subject = random.choice(DEPTS[department_name])
            general = random.random() < 0.08

            if any(word in subject for word in NEG):
                sentiment = "Negative"
            elif any(word in subject for word in POS):
                sentiment = "Positive"
            else:
                sentiment = "Neutral"

            r = random.random()
            if (sentiment == "Negative" and r < 0.7) or r < 0.15:
                level = levels[1]
            elif r < 0.65:
                level = levels[2]
            else:
                level = levels[3]

            received = now - timedelta(
                days=random.randint(0, 29),
                hours=random.randint(0, 23),
                minutes=random.randint(0, 59),
            )
            successful = random.random() > 0.03

            db.add(
                EmailLog(
                    client_id=client.id,
                    department_id=(
                        None if general else departments[department_name].id
                    ),
                    message_id=f"<demo-{i}@mail.example.com>",
                    gmail_message_id=None,
                    forwarded_message_id=None,
                    subject=subject,
                    sender=f"customer{random.randint(1, 40)}@example.org",
                    sender_name=f"Customer {random.randint(1, 40)}",
                    has_attachments=random.random() < 0.2,
                    received_at=received,
                    dept_label=department_name,
                    dept_confidence=round(random.uniform(0.55, 0.98), 2),
                    routing_status=(
                        "General"
                        if general
                        else "Sent"
                        if successful
                        else "Failed"
                    ),
                    analysis_status="Done",
                    profile_id=profile.id,
                    sentiment=sentiment,
                    sentiment_confidence=round(random.uniform(0.6, 0.98), 2),
                    sentiment_reason=(
                        "Matches the client's definition of "
                        + sentiment.lower()
                        + " mails."
                    ),
                    importance_level_id=level.id,
                    importance_confidence=round(random.uniform(0.6, 0.98), 2),
                    importance_reason=f"Fits level {level.name}.",
                    needs_review=random.random() < 0.06,
                    is_spam=(
                        level.rank_order == 3 and random.random() < 0.2
                    ),
                    llm_model="demo",
                )
            )

        db.commit()

        for day_offset in range(30):
            stats_service.refresh_day(
                db,
                client.id,
                (now - timedelta(days=day_offset)).date(),
            )

        print(
            "Demo ready. Logins (password Demo1234): "
            "demo.main@example.com, sales.head@example.com, "
            "hr.head@example.com, finance.head@example.com, "
            "support.head@example.com"
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()