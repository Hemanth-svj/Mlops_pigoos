"""Reference seed script for Stage 1 database setup.

Follows strict data honesty rules:
- Does NOT invent or guess the 4 SK Swine Farm breed names; seeds 4 configurable
  placeholder slots pending verification against actual farm records.
- Seeds sample biosecurity farm locations clearly marked `is_sample_data=True`.
- Does NOT insert fabricated pigs, breeding, health, or purchase records.
- Does NOT create a default user with a hardcoded password.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

import database.models  # noqa: F401
from database.base import SessionLocal
from database.init_db import init_db
from database.models import BreedMaster, FarmLocation

CONFIGURABLE_BREED_SLOTS = [
    {
        "breed_code": "SK-BREED-01",
        "breed_name": "Configurable Breed Slot 1 (Pending Farm Verification)",
        "species": "pig",
        "data_origin": "configurable_placeholder",
        "avg_gestation_days": 114,
        "target_weaning_days": 28,
        "notes": "Placeholder slot 1 of 4 for SK Swine Farm breeds. Update with verified breed name.",
    },
    {
        "breed_code": "SK-BREED-02",
        "breed_name": "Configurable Breed Slot 2 (Pending Farm Verification)",
        "species": "pig",
        "data_origin": "configurable_placeholder",
        "avg_gestation_days": 114,
        "target_weaning_days": 28,
        "notes": "Placeholder slot 2 of 4 for SK Swine Farm breeds. Update with verified breed name.",
    },
    {
        "breed_code": "SK-BREED-03",
        "breed_name": "Configurable Breed Slot 3 (Pending Farm Verification)",
        "species": "pig",
        "data_origin": "configurable_placeholder",
        "avg_gestation_days": 114,
        "target_weaning_days": 28,
        "notes": "Placeholder slot 3 of 4 for SK Swine Farm breeds. Update with verified breed name.",
    },
    {
        "breed_code": "SK-BREED-04",
        "breed_name": "Configurable Breed Slot 4 (Pending Farm Verification)",
        "species": "pig",
        "data_origin": "configurable_placeholder",
        "avg_gestation_days": 114,
        "target_weaning_days": 28,
        "notes": "Placeholder slot 4 of 4 for SK Swine Farm breeds. Update with verified breed name.",
    },
]

SAMPLE_LOCATIONS = [
    {
        "location_code": "SAMPLE-ZONE-QUAR",
        "name": "[Sample] Quarantine Isolation Pen",
        "zone_type": "quarantine",
        "biosecurity_level": "quarantine",
        "capacity": 10,
        "status": "active",
        "is_sample_data": True,
        "notes": "[SAMPLE DATA] Example isolation zone for newly arrived or sick animals.",
    },
    {
        "location_code": "SAMPLE-ZONE-FARR",
        "name": "[Sample] Farrowing Unit A",
        "zone_type": "farrowing",
        "biosecurity_level": "high_restriction",
        "capacity": 12,
        "status": "active",
        "is_sample_data": True,
        "notes": "[SAMPLE DATA] Example farrowing barn with restricted biosecurity access.",
    },
    {
        "location_code": "SAMPLE-ZONE-GEST",
        "name": "[Sample] Gestation & Breeding Pen",
        "zone_type": "gestation",
        "biosecurity_level": "controlled",
        "capacity": 30,
        "status": "active",
        "is_sample_data": True,
        "notes": "[SAMPLE DATA] Example gestation housing zone.",
    },
]


def seed_reference_data(db: Session) -> dict[str, int]:
    """Idempotently insert configurable breed slots and clearly labelled sample locations."""
    breeds_added = 0
    for slot in CONFIGURABLE_BREED_SLOTS:
        exists = db.query(BreedMaster).filter(BreedMaster.breed_code == slot["breed_code"]).first()
        if not exists:
            db.add(BreedMaster(**slot))
            breeds_added += 1

    locations_added = 0
    for loc in SAMPLE_LOCATIONS:
        exists = (
            db.query(FarmLocation)
            .filter(FarmLocation.location_code == loc["location_code"])
            .first()
        )
        if not exists:
            db.add(FarmLocation(**loc))
            locations_added += 1

    db.commit()
    return {"breeds_added": breeds_added, "sample_locations_added": locations_added}


if __name__ == "__main__":
    init_db()
    with SessionLocal() as session:
        result = seed_reference_data(session)
        print(f"Reference seed complete: {result}")
