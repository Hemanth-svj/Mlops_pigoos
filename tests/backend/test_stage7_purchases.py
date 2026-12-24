"""Stage 7 Purchase, Supplier, Livestock Transaction, Payment Ledger, Analytics & RBAC tests."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient

from database.models import PigMaster
from tests.backend.test_stage2_apis import _auth_header, _bootstrap_users, client_and_db  # noqa: F401


def test_stage7_suppliers_purchases_livestock_payments_analytics_and_rbac(client_and_db) -> None:
    client: TestClient
    client, testing_session = client_and_db
    tokens = _bootstrap_users(client)

    admin_hdr = _auth_header(tokens["admin"])
    mgr_hdr = _auth_header(tokens["farm_manager"])
    vet_hdr = _auth_header(tokens["veterinarian"])
    staff_hdr = _auth_header(tokens["staff"])

    today = date.today()
    yesterday = today - timedelta(days=1)

    # 1. Empty state summary checks
    empty_sum = client.get("/api/v1/purchases/summary", headers=mgr_hdr)
    assert empty_sum.status_code == 200
    assert empty_sum.json()["total_records"] == 0
    assert empty_sum.json()["total_spend"] == 0.0

    # 2. Supplier CRUD, validation & duplicate prevention
    bad_phone = client.post(
        "/api/v1/suppliers",
        headers=mgr_hdr,
        json={"supplier_name": "Bad Phone Vendor", "phone": "abc"},
    )
    assert bad_phone.status_code == 422

    bad_email = client.post(
        "/api/v1/suppliers",
        headers=mgr_hdr,
        json={"supplier_name": "Bad Email Vendor", "email": "not-an-email"},
    )
    assert bad_email.status_code == 422

    sup1 = client.post(
        "/api/v1/suppliers",
        headers=mgr_hdr,
        json={
            "supplier_code": "SUP-S7-01",
            "supplier_name": "Green Valley Feed Co",
            "supplier_type": "feed",
            "contact_person": "Ramesh",
            "phone": "+91 9876543210",
            "email": "orders@greenvalley.test",
            "gst_number": "29ABCDE1234F1Z5",
        },
    )
    assert sup1.status_code == 201
    sup1_id = sup1.json()["id"]

    # Duplicate supplier name & GST blocked with 409
    dup_sup = client.post(
        "/api/v1/suppliers",
        headers=mgr_hdr,
        json={"supplier_name": "green valley feed co", "supplier_type": "feed"},
    )
    assert dup_sup.status_code == 409

    # Edit supplier info
    upd_sup = client.put(
        f"/api/v1/suppliers/{sup1_id}",
        headers=mgr_hdr,
        json={"contact_person": "Suresh"},
    )
    assert upd_sup.status_code == 200
    assert upd_sup.json()["contact_person"] == "Suresh"

    # RBAC: Staff cannot access supplier endpoint or create purchases
    assert client.get("/api/v1/suppliers", headers=staff_hdr).status_code == 403
    assert (
        client.post(
            "/api/v1/suppliers",
            headers=vet_hdr,
            json={"supplier_name": "Vet Blocked Sup"},
        ).status_code
        == 403
    )

    # Seed breed + location + existing pig
    breed_id = client.post(
        "/api/v1/breeds",
        headers=mgr_hdr,
        json={"breed_code": "S7-BR", "breed_name": "Stage7 Breed"},
    ).json()["id"]
    loc_id = client.post(
        "/api/v1/locations",
        headers=mgr_hdr,
        json={"location_code": "S7-PEN", "name": "Quarantine Entry Pen", "zone_type": "quarantine"},
    ).json()["id"]
    existing_pig_id = client.post(
        "/api/v1/pigs",
        headers=mgr_hdr,
        json={"pig_code": "S7-EX-01", "breed_id": breed_id, "gender": "male"},
    ).json()["id"]

    # 3. Purchase calculations: tax + discount + server validation
    neg_final = client.post(
        "/api/v1/purchases",
        headers=mgr_hdr,
        json={
            "purchase_date": today.isoformat(),
            "category": "feed",
            "item_name": "Invalid Discount Item",
            "quantity": 10,
            "unit": "kg",
            "unit_cost": 50,
            "discount_amount": 600,
        },
    )
    assert neg_final.status_code == 422

    # Link pig on non-livestock rejected
    bad_pig_cat = client.post(
        "/api/v1/purchases",
        headers=mgr_hdr,
        json={
            "purchase_date": today.isoformat(),
            "category": "feed",
            "item_name": "Pig Feed Bag",
            "quantity": 5,
            "unit": "bags",
            "unit_cost": 1000,
            "pig_id": existing_pig_id,
        },
    )
    assert bad_pig_cat.status_code == 422

    # Valid feed purchase with tax & discount + partial receipt
    feed_pur = client.post(
        "/api/v1/purchases",
        headers=mgr_hdr,
        json={
            "purchase_code": "PUR-S7-FEED",
            "purchase_date": yesterday.isoformat(),
            "supplier_id": sup1_id,
            "category": "feed",
            "item_name": "Grower Pellet Feed",
            "quantity": 10,
            "unit": "bags",
            "unit_cost": 1200,
            "tax_amount": 600,
            "discount_amount": 100,
            "payment_status": "pending",
            "received_quantity": 6,
            "receipt_status": "partial",
            "received_by": "Storekeeper",
            "batch_or_invoice_no": "INV-GV-101",
        },
    )
    assert feed_pur.status_code == 201
    feed_body = feed_pur.json()
    feed_id = feed_body["id"]
    assert feed_body["total_cost"] == 12000.0
    assert feed_body["final_amount"] == 12500.0  # 12000 + 600 - 100
    assert feed_body["remaining_balance"] == 12500.0
    assert feed_body["received_quantity"] == 6.0
    assert feed_body["receipt_status"] == "partial"

    # Cannot delete linked supplier -> 409, can mark inactive with archive=true
    assert client.delete(f"/api/v1/suppliers/{sup1_id}", headers=mgr_hdr).status_code == 409

    # 4. Payment tracking: partial payments + overpayment rejection + full settlement
    overpay = client.post(
        f"/api/v1/purchases/{feed_id}/payments",
        headers=mgr_hdr,
        json={"payment_date": today.isoformat(), "amount_paid": 13000.0, "payment_method": "upi"},
    )
    assert overpay.status_code == 422

    part1 = client.post(
        f"/api/v1/purchases/{feed_id}/payments",
        headers=mgr_hdr,
        json={
            "payment_date": today.isoformat(),
            "amount_paid": 5000.0,
            "payment_method": "upi",
            "transaction_reference": "UTR-5000",
        },
    )
    assert part1.status_code == 201
    assert part1.json()["payment_status"] == "partially_paid"
    assert part1.json()["remaining_balance"] == 7500.0

    part2 = client.post(
        f"/api/v1/purchases/{feed_id}/payments",
        headers=mgr_hdr,
        json={
            "payment_date": today.isoformat(),
            "amount_paid": 7500.0,
            "payment_method": "bank_transfer",
            "transaction_reference": "NEFT-7500",
        },
    )
    assert part2.status_code == 201
    assert part2.json()["payment_status"] == "paid"
    assert part2.json()["remaining_balance"] == 0.0
    assert len(part2.json()["payments"]) == 2

    # Purchase with recorded payments cannot be hard-deleted
    assert client.delete(f"/api/v1/purchases/{feed_id}", headers=admin_hdr).status_code == 409

    # 5. Atomic Livestock Purchase: Register new pig + Transaction rollback check
    # Failure due to duplicate purchase_code MUST roll back new pig creation
    rollback_res = client.post(
        "/api/v1/purchases",
        headers=mgr_hdr,
        json={
            "purchase_code": "PUR-S7-FEED",  # duplicate!
            "purchase_date": today.isoformat(),
            "category": "livestock",
            "item_name": "Should Rollback Pig",
            "quantity": 1,
            "unit": "head",
            "unit_cost": 15000,
            "new_pig": {
                "pig_code": "S7-ORPHAN-FAIL",
                "breed_id": breed_id,
                "gender": "female",
            },
        },
    )
    assert rollback_res.status_code == 409
    with testing_session() as db:
        assert db.query(PigMaster).filter(PigMaster.pig_code == "S7-ORPHAN-FAIL").first() is None

    # Valid atomic livestock purchase creating S7-PUR-01
    live_sup_id = client.post(
        "/api/v1/suppliers",
        headers=mgr_hdr,
        json={"supplier_name": "SK Breeders Assoc", "supplier_type": "livestock"},
    ).json()["id"]

    live_pur = client.post(
        "/api/v1/purchases",
        headers=mgr_hdr,
        json={
            "purchase_code": "PUR-S7-PIG1",
            "purchase_date": today.isoformat(),
            "supplier_id": live_sup_id,
            "category": "livestock",
            "item_name": "Purebred Breeding Gilt",
            "quantity": 1,
            "unit": "head",
            "unit_cost": 18500,
            "payment_status": "pending",
            "receipt_status": "received",
            "new_pig": {
                "pig_code": "S7-PUR-01",
                "name_or_tag": "Bella",
                "breed_id": breed_id,
                "gender": "female",
                "pig_category": "gilt",
                "current_weight_kg": 48.0,
                "current_location_id": loc_id,
            },
        },
    )
    assert live_pur.status_code == 201
    new_pig_id = live_pur.json()["pig_id"]
    assert new_pig_id is not None
    assert live_pur.json()["pig_code"] == "S7-PUR-01"

    # Link existing pig to livestock purchase
    link_pur = client.post(
        "/api/v1/purchases",
        headers=mgr_hdr,
        json={
            "purchase_date": today.isoformat(),
            "supplier_id": live_sup_id,
            "category": "livestock",
            "item_name": "Linked Boar Acquisition",
            "quantity": 1,
            "unit": "head",
            "unit_cost": 22000,
            "pig_id": existing_pig_id,
        },
    )
    assert link_pur.status_code == 201

    # 6. Pig Profile integration + Financial RBAC check
    vet_hist = client.get(f"/api/v1/pigs/{new_pig_id}/history", headers=vet_hdr).json()
    assert vet_hist["purchase_visibility_restricted"] is False
    assert len(vet_hist["purchase_records"]) == 1
    assert vet_hist["purchase_records"][0]["supplier_name"] == "SK Breeders Assoc"
    assert vet_hist["purchase_records"][0]["final_amount"] == 18500.0

    staff_hist = client.get(f"/api/v1/pigs/{new_pig_id}/history", headers=staff_hdr).json()
    assert staff_hist["purchase_visibility_restricted"] is True
    assert staff_hist["purchase_records"] == []

    # 7. Safe Invoice Upload / Download & File Type Validation
    bad_inv = client.post(
        f"/api/v1/purchases/{feed_id}/invoice",
        headers=mgr_hdr,
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_inv.status_code == 422

    ok_inv = client.post(
        f"/api/v1/purchases/{feed_id}/invoice",
        headers=mgr_hdr,
        files={"file": ("invoice_101.pdf", b"%PDF-1.4 fake pdf content", "application/pdf")},
    )
    assert ok_inv.status_code == 200
    assert ok_inv.json()["has_invoice_attachment"] is True
    assert "uploads" not in str(ok_inv.json()).lower()  # never leak private filesystem path

    dl_inv = client.get(f"/api/v1/purchases/{feed_id}/invoice", headers=mgr_hdr)
    assert dl_inv.status_code == 200
    assert dl_inv.content.startswith(b"%PDF")

    # 8. Filters, Supplier History, Summary, Analytics & CSV Export
    sup_hist = client.get(f"/api/v1/suppliers/{sup1_id}", headers=mgr_hdr).json()
    assert sup_hist["supplier"]["purchase_count"] == 1
    assert sup_hist["supplier"]["total_spend"] == 12500.0
    assert len(sup_hist["purchases"]) == 1

    filt = client.get(
        f"/api/v1/purchases?category=feed&supplier_id={sup1_id}&payment_status=paid",
        headers=mgr_hdr,
    ).json()
    assert filt["total"] == 1

    ana = client.get("/api/v1/purchases/analytics", headers=mgr_hdr).json()
    assert len(ana["monthly_expenditure"]) >= 1
    assert len(ana["by_category"]) >= 2
    assert len(ana["by_supplier"]) >= 2
    assert len(ana["payment_breakdown"]) >= 2

    # CSV export allowed for admin/farm_manager, denied for staff
    assert client.get("/api/v1/purchases/export.csv", headers=staff_hdr).status_code == 403
    csv_res = client.get("/api/v1/purchases/export.csv", headers=mgr_hdr)
    assert csv_res.status_code == 200
    assert "PUR-S7-FEED" in csv_res.text
    assert "PUR-S7-PIG1" in csv_res.text

    # Custom category creation & discovery
    cust_cat = client.post(
        "/api/v1/purchases",
        headers=mgr_hdr,
        json={
            "purchase_date": today.isoformat(),
            "category": "bedding_supplies",
            "item_name": "Straw Bedding Bales",
            "quantity": 20,
            "unit": "bags",
            "unit_cost": 150,
        },
    )
    assert cust_cat.status_code == 201
    cat_opts = client.get("/api/v1/purchases/categories", headers=mgr_hdr).json()
    assert any(c["code"] == "bedding_supplies" and c["is_custom"] is True for c in cat_opts)
