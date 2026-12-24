"""Stage 1 SQLAlchemy ORM, relationship, and constraint verification tests.

Uses an isolated temporary SQLite database so development farm_portal.db
never receives test/synthetic pig records.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

import database.models  # noqa: F401
from database.base import Base
from database.models import (
    AIPrediction,
    AuditLog,
    BiosecurityEvent,
    BreedMaster,
    BreedingRecord,
    ChatMessage,
    ChatSession,
    FarmLocation,
    FarrowingRecord,
    HealthTreatmentRecord,
    MLModelRun,
    PigMaster,
    PigWeightLog,
    PurchaseRecord,
    ReportsArchive,
    User,
    VaccinationRecord,
    VisionAnalysis,
)
from database.seed_data import seed_reference_data

EXPECTED_TABLES = {
    "breed_master",
    "pig_master",
    "breeding_records",
    "farrowing_records",
    "vaccination_records",
    "health_treatment_records",
    "purchase_records",
    "reports_archive",
    "farm_locations",
    "biosecurity_events",
    "pig_weight_logs",
    "suppliers",
    "purchase_payments",
    "visitor_logs",
    "cleaning_tasks",
    "animal_movements",
    "ai_predictions",
    "ml_model_runs",
    "vision_analyses",
    "chat_sessions",
    "chat_messages",
    "users",
    "audit_logs",
}


@pytest.fixture()
def db_session(tmp_path) -> Session:
    db_file = tmp_path / "test_stage1.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON;")
        cur.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_all_18_tables_created(db_session: Session) -> None:
    inspector = inspect(db_session.get_bind())
    actual_tables = set(inspector.get_table_names())
    assert EXPECTED_TABLES.issubset(actual_tables)
    assert len(actual_tables) == 23


def test_seed_reference_data_is_honest_and_idempotent(db_session: Session) -> None:
    first = seed_reference_data(db_session)
    assert first == {"breeds_added": 4, "sample_locations_added": 3}

    second = seed_reference_data(db_session)
    assert second == {"breeds_added": 0, "sample_locations_added": 0}

    breeds = db_session.query(BreedMaster).all()
    assert len(breeds) == 4
    assert all(b.data_origin == "configurable_placeholder" for b in breeds)

    locations = db_session.query(FarmLocation).all()
    assert len(locations) == 3
    assert all(loc.is_sample_data is True for loc in locations)


def test_core_and_supporting_relationships(db_session: Session) -> None:
    breed = BreedMaster(breed_code="T-BR-1", breed_name="Test Breed", data_origin="test")
    loc = FarmLocation(location_code="T-LOC-1", name="Test Pen", is_sample_data=True)
    user = User(
        username="test_mgr",
        email="mgr@example.test",
        full_name="Test Manager",
        hashed_password="not-a-real-password-hash",
        role="farm_manager",
    )
    db_session.add_all([breed, loc, user])
    db_session.flush()

    sow = PigMaster(
        pig_code="T-SOW-001",
        breed_id=breed.id,
        current_location_id=loc.id,
        gender="female",
        pig_category="sow",
        date_of_birth=date(2025, 1, 10),
        current_weight_kg=165.0,
    )
    boar = PigMaster(
        pig_code="T-BOAR-001",
        breed_id=breed.id,
        current_location_id=loc.id,
        gender="male",
        pig_category="boar",
        date_of_birth=date(2024, 11, 5),
        current_weight_kg=195.0,
    )
    db_session.add_all([sow, boar])
    db_session.flush()

    breeding = BreedingRecord(
        sow_id=sow.id,
        boar_id=boar.id,
        breed_id=breed.id,
        cycle_number=1,
        lifecycle_stage="farrowing",
        heat_detected_date=date(2026, 1, 1),
        mating_date=date(2026, 1, 2),
        pregnancy_check_date=date(2026, 1, 25),
        pregnancy_confirmed=True,
        expected_farrowing_date=date(2026, 4, 26),
        conception_success=True,
    )
    db_session.add(breeding)
    db_session.flush()

    farrowing = FarrowingRecord(
        breeding_record_id=breeding.id,
        sow_id=sow.id,
        farrowing_pen_id=loc.id,
        actual_farrowing_date=date(2026, 4, 25),
        total_born=10,
        born_alive=9,
        stillborn=1,
        mummified=0,
        weaning_date=date(2026, 5, 23),
        weaned_count=9,
    )
    vacc = VaccinationRecord(
        pig_id=sow.id,
        location_id=loc.id,
        vaccine_name="CSF Vaccine",
        administered_date=date(2026, 2, 1),
        next_due_date=date(2026, 8, 1),
        status="completed",
    )
    health = HealthTreatmentRecord(
        pig_id=sow.id,
        location_id=loc.id,
        record_date=date(2026, 2, 5),
        observed_weight_kg=166.5,
        outcome_status="recovered",
    )
    weight = PigWeightLog(pig_id=sow.id, measured_date=date(2026, 2, 5), weight_kg=166.5)
    bio = BiosecurityEvent(
        location_id=loc.id,
        pig_id=sow.id,
        event_date=datetime.now(timezone.utc),
        event_category="sanitation",
        description="Pen disinfected",
    )
    purchase = PurchaseRecord(
        purchase_code="T-PUR-001",
        purchase_date=date(2026, 2, 1),
        category="feed",
        item_name="Starter Feed",
        quantity=50.0,
        unit="kg",
        unit_cost=40.0,
        total_cost=2000.0,
    )
    report = ReportsArchive(
        report_code="T-REP-001",
        report_type="farm_summary",
        title="Test Summary",
        date_from=date(2026, 1, 1),
        date_to=date(2026, 2, 1),
    )
    ml_run = MLModelRun(
        model_family="xgboost",
        task_name="conception_success",
        version_tag="v0-test",
        dataset_source="synthetic_dev",
        train_samples=10,
        val_samples=2,
        metrics={"accuracy": 0.0},
        artifact_path="ai_engine/artifacts/test.json",
    )
    ai_pred = AIPrediction(
        pig_id=sow.id,
        breeding_record_id=breeding.id,
        model_family="xgboost",
        task_name="conception_success",
        model_version="v0-test",
        data_source_label="synthetic_dev",
        input_features={"parity": 1},
        predicted_output={"probability": 0.5},
    )
    vision = VisionAnalysis(
        location_id=loc.id,
        pig_id=sow.id,
        media_type="image",
        original_filename="test.jpg",
        stored_path="uploads/images/test.jpg",
        detected_pig_count=1,
    )
    session_chat = ChatSession(user_id=user.id, title="Test Chat")
    db_session.add(session_chat)
    db_session.flush()
    msg = ChatMessage(session_id=session_chat.id, role="user", content="Biosecurity checklist?")
    audit = AuditLog(user_id=user.id, action="create", entity_type="pig_master", entity_id="1")

    db_session.add_all(
        [farrowing, vacc, health, weight, bio, purchase, report, ml_run, ai_pred, vision, msg, audit]
    )
    db_session.commit()

    db_session.refresh(sow)
    assert sow.breed.breed_code == "T-BR-1"
    assert sow.current_location.location_code == "T-LOC-1"
    assert len(sow.sow_breeding_records) == 1
    assert sow.sow_breeding_records[0].farrowing_record.born_alive == 9
    assert len(sow.vaccination_records) == 1
    assert len(sow.health_treatment_records) == 1
    assert len(sow.weight_logs) == 1


def test_database_constraints_reject_invalid_data(db_session: Session) -> None:
    breed = BreedMaster(breed_code="T-BR-C", breed_name="Constraint Breed")
    db_session.add(breed)
    db_session.commit()

    # Negative weight must fail
    bad_pig = PigMaster(
        pig_code="BAD-WEIGHT",
        breed_id=breed.id,
        gender="female",
        current_weight_kg=-5.0,
    )
    db_session.add(bad_pig)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Duplicate pig_code must fail
    breed = db_session.query(BreedMaster).filter_by(breed_code="T-BR-C").one()
    p1 = PigMaster(pig_code="DUP-001", breed_id=breed.id, gender="female", current_weight_kg=50.0)
    db_session.add(p1)
    db_session.commit()

    p2 = PigMaster(pig_code="DUP-001", breed_id=breed.id, gender="male", current_weight_kg=60.0)
    db_session.add(p2)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # born_alive + stillborn + mummified > total_born must fail
    breed = db_session.query(BreedMaster).filter_by(breed_code="T-BR-C").one()
    sow = PigMaster(pig_code="SOW-C1", breed_id=breed.id, gender="female")
    db_session.add(sow)
    db_session.flush()
    br = BreedingRecord(sow_id=sow.id, breed_id=breed.id, cycle_number=1)
    db_session.add(br)
    db_session.commit()
    bad_farrow = FarrowingRecord(
        breeding_record_id=br.id,
        sow_id=sow.id,
        actual_farrowing_date=date(2026, 4, 1),
        total_born=5,
        born_alive=4,
        stillborn=2,
        mummified=0,
    )
    db_session.add(bad_farrow)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    # Negative purchase quantity must fail
    bad_purchase = PurchaseRecord(
        purchase_code="BAD-PUR",
        purchase_date=date(2026, 1, 1),
        category="feed",
        item_name="Corn",
        quantity=-1.0,
        unit="kg",
        unit_cost=10.0,
        total_cost=10.0,
    )
    db_session.add(bad_purchase)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
