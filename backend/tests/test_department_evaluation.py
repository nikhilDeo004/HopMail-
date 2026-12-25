import json
from pathlib import Path
from types import SimpleNamespace
from datetime import timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.core.scope import Scope
from app.db.types import utcnow
from app.models.client import Client, Department
from app.models.mail import EmailLog, MailFeedback
from app.models.user import User
from app.services.profile_service import apply_department_calibration, department_accuracy
from app.services.mail_service import confirm_department
from app.worker import department_decision
from app.worker.ai.routing_rules import match_routing_rules
from app.worker.ai.prompt_builder import build_messages
from app.worker.ai.hf_classifier import classify_department


CASES = json.loads(
    (Path(__file__).parent / "data" / "department_evaluation.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_curated_department_evaluation_rules(case):
    departments = [
        SimpleNamespace(
            id=index,
            name=name,
            is_active=True,
            routing_keywords=case["rules"].get(name, []),
        )
        for index, name in enumerate(case["rules"], start=1)
    ]
    matched = match_routing_rules(case["subject"], case["body"], departments)

    if case["department"] is None and len(case["rules"]) > 1:
        assert matched.conflict, case["id"]
    elif case["department"] is None:
        assert not matched.matches, case["id"]
    else:
        assert matched.matched_department is not None, case["id"]
        assert matched.matched_department.name == case["department"]
        assert not matched.conflict


def test_prompt_contains_multiple_guidance_layers_and_separate_subject_body():
    messages = build_messages(
        task={"email": {"subject": "Payroll question", "body": "Please review."}},
        correction_examples=[{"subject": "Payslip issue", "department": "HR"}],
    )
    assert messages[0]["role"] == "system"
    assert "subject" in messages[-1]["content"]
    assert "body" in messages[-1]["content"]
    assert any("previously_reviewed_example" in message["content"] for message in messages)


def test_subject_terms_are_weighted_more_than_body_terms():
    hr = SimpleNamespace(
        id=1,
        name="HR",
        description="Payroll",
        is_active=True,
        routing_keywords=[],
    )
    sales = SimpleNamespace(
        id=2,
        name="Sales",
        description="Customer quotes and orders",
        is_active=True,
        routing_keywords=[],
    )
    subject_signal = classify_department(
        "",
        [hr, sales],
        confidence_limit=0,
        subject="Payroll question",
        body="Could someone please help?",
    )
    body_signal = classify_department(
        "",
        [hr, sales],
        confidence_limit=0,
        subject="Question",
        body="Could someone please help with payroll?",
    )
    assert subject_signal.candidate_department_name == "HR"
    assert body_signal.candidate_department_name == "HR"
    assert subject_signal.confidence > body_signal.confidence


def test_configured_phrase_does_not_match_inside_a_longer_word():
    sales = SimpleNamespace(
        id=1,
        name="Sales",
        is_active=True,
        routing_keywords=["sales"],
    )
    result = match_routing_rules("Wholesale pricing information", "", [sales])
    assert result.matched_department is None
    assert result.matches == []


def test_reviewed_accuracy_and_threshold_use_labeled_results():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        client = Client(
            company_name="Evaluation Co",
            main_mail="head@example.test",
            status="Active",
        )
        db.add(client)
        db.flush()
        head = User(
            name="Head",
            email="head@example.test",
            password_hash="test-hash",
            role="ClientHead",
            client_id=client.id,
            is_verified=True,
            is_active=True,
        )
        db.add(head)
        db.flush()
        client.head_user_id = head.id
        hr = Department(client_id=client.id, name="HR", dept_mail="hr@example.test")
        sales = Department(client_id=client.id, name="Sales", dept_mail="sales@example.test")
        db.add_all([hr, sales])
        db.flush()

        examples = []
        for index in range(10):
            predicted = "Sales" if index == 9 else "HR"
            actual = "HR"
            email_log = EmailLog(
                client_id=client.id,
                department_id=hr.id,
                message_id=f"<evaluation-{index}@example.test>",
                gmail_message_id=f"evaluation-{index}",
                subject=f"Reviewed sample {index}",
                received_at=utcnow(),
                routing_status="Sent",
                analysis_status="Done",
                dept_label=actual,
                ai_dept_label=predicted,
                dept_confidence=0.75,
                dept_source="consensus",
            )
            examples.append((email_log, actual))

        low_mail = EmailLog(
            client_id=client.id,
            department_id=hr.id,
            message_id="<evaluation-low@example.test>",
            gmail_message_id="evaluation-low",
            subject="Low confidence sample",
            received_at=utcnow(),
            routing_status="Sent",
            analysis_status="Done",
            dept_label="HR",
            ai_dept_label="Sales",
            dept_confidence=0.55,
            dept_source="local",
        )
        examples.append((low_mail, "HR"))
        general_mail = EmailLog(
            client_id=client.id,
            message_id="<evaluation-general@example.test>",
            gmail_message_id="evaluation-general",
            subject="General sample",
            received_at=utcnow(),
            routing_status="General",
            analysis_status="Done",
            ai_dept_label="General",
            dept_confidence=0.40,
            dept_source="uncertain",
        )
        examples.append((general_mail, "General"))

        for index, (email_log, actual) in enumerate(examples):
            db.add(email_log)
            db.flush()
            if email_log is general_mail:
                continue
            db.add(MailFeedback(
                email_log_id=email_log.id,
                client_id=client.id,
                user_id=head.id,
                field="department",
                old_value=actual if email_log.ai_dept_label == actual else "General",
                new_value=actual,
                subject_snapshot=email_log.subject,
                created_at=utcnow() - timedelta(minutes=index),
            ))
        db.commit()

        confirm_department(
            db,
            head,
            Scope(role="ClientHead", client_id=client.id),
            general_mail.id,
        )

        report = department_accuracy(db, client.id)
        assert report["reviewed_sample_count"] == 12
        assert report["reviewed_sample_accuracy"] == pytest.approx(10 / 12, abs=0.001)
        assert report["recommendation"]["threshold"] == 0.75
        assert report["recommendation"]["reviewed_at_or_above"] == 10
        assert report["monthly_trend"]
        assert "HR" in report["monthly_trend"][0]["departments"]
        applied = apply_department_calibration(db, client.id, head.id)
        assert applied["current_threshold"] == 0.75
    finally:
        db.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_hybrid_uses_consensus_and_sends_conflicts_to_general(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        client = Client(
            company_name="Hybrid Co",
            main_mail="head@hybrid.test",
            status="Active",
            dept_confidence_limit=0.70,
        )
        db.add(client)
        db.commit()
        departments = [
            SimpleNamespace(id=1, name="HR", is_active=True, description="People and payroll", routing_keywords=[]),
            SimpleNamespace(id=2, name="Sales", is_active=True, description="Quotes and pricing", routing_keywords=[]),
        ]
        profile = SimpleNamespace(
            general_context="",
            positive_desc="Positive wording used by this company.",
            negative_desc="Negative wording used by this company.",
            neutral_desc="Neutral wording used by this company.",
            levels=[],
        )
        monkeypatch.setattr(
            department_decision,
            "classify_local",
            lambda *args, **kwargs: SimpleNamespace(
                candidate_department_id=1,
                candidate_department_name="HR",
                confidence=0.88,
                reason="Payroll matched",
            ),
        )
        ollama_answer = {"department": "HR", "department_confidence": 0.91}
        monkeypatch.setattr(
            department_decision,
            "classify_with_ollama",
            lambda **kwargs: ollama_answer,
        )

        agreed = department_decision.classify_department_decision(
            db, client, profile, departments,
            subject="Payroll discrepancy",
            body="Please review my payslip.",
            combined_text="Subject: Payroll discrepancy\nPlease review my payslip.",
        )
        assert agreed["department_name"] == "HR"
        assert agreed["source"] == "consensus"
        assert not agreed["disagreement"]

        ollama_answer.update(department="Sales", department_confidence=0.93)
        conflicted = department_decision.classify_department_decision(
            db, client, profile, departments,
            subject="Payroll discrepancy",
            body="Please review my payslip.",
            combined_text="Subject: Payroll discrepancy\nPlease review my payslip.",
        )
        assert conflicted["department_name"] is None
        assert conflicted["source"] == "disagreement"
        assert conflicted["disagreement"]
    finally:
        db.close()
        Base.metadata.drop_all(engine)
        engine.dispose()
