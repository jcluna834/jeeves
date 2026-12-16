"""API tests covering the full reviewer workflow on the demo dataset."""

from app.config import get_settings

SAMPLES = get_settings().sample_receipts_dir


def seed_and_upload_samples(client) -> dict:
    client.post("/api/demo/reset")
    response = client.post("/api/demo/load-samples")
    assert response.status_code == 202
    return response.json()


def by_name(client) -> dict[str, dict]:
    return {r["file_name"].split("-")[0]: r for r in client.get("/api/receipts").json()}


def review_match_for(client, receipt_code: str) -> dict:
    receipt = by_name(client)[receipt_code]
    return client.get(f"/api/matches/{receipt['match_id']}").json()


def test_health_and_config(client):
    assert client.get("/health").json() == {"status": "ok"}
    config = client.get("/api/config").json()
    assert config["demo_mode"] is True
    assert config["as_of_date"] == "2026-12-15"


def test_reset_loads_transactions_without_receipts(client):
    summary = client.post("/api/demo/reset").json()
    assert summary["transactions"]["total"] == 22
    # Posted on or before 2026-12-07 (more than 7 days before the as-of date) = missing.
    assert summary["transactions"]["by_status"] == {"missing": 14, "pending": 8}
    assert summary["receipts"]["total"] == 0


def test_full_demo_reconciles_as_designed(client):
    upload = seed_and_upload_samples(client)
    assert len(upload["receipts"]) == 16

    summary = client.get("/api/summary").json()
    assert summary["receipts"]["by_status"] == {"matched": 12, "needs_review": 3, "unmatched": 1}
    assert summary["transactions"]["by_status"] == {
        "matched": 12,
        "needs_review": 3,
        "missing": 3,
        "pending": 4,
    }
    assert 0 < summary["spend"]["reconciled_pct"] < 1

    queue = client.get("/api/matches", params={"status": "needs_review"}).json()
    assert len(queue) == 3
    assert queue[0]["score"] <= queue[-1]["score"]  # lowest score first
    assert queue[0]["blockers"] and queue[0]["reasons"]


def test_reuploading_is_deduplicated(client):
    seed_and_upload_samples(client)
    again = client.post("/api/demo/load-samples").json()
    assert again["receipts"] == []
    assert again["duplicates"] == 16


def test_unknown_receipt_fails_with_message_in_demo_mode(client):
    client.post("/api/demo/reset")
    files = {"files": ("mine.png", b"\x89PNG not a sample", "image/png")}
    client.post("/api/receipts", files=files)
    [receipt] = client.get("/api/receipts").json()
    assert receipt["status"] == "failed"
    assert "ANTHROPIC_API_KEY" in receipt["error"]


def test_unsupported_file_type_is_rejected(client):
    files = {"files": ("notes.txt", b"hello", "text/plain")}
    result = client.post("/api/receipts", files=files).json()
    assert result["receipts"] == []
    assert "Unsupported file type" in result["rejected"][0]


def test_confirm_moves_match_out_of_review(client):
    seed_and_upload_samples(client)
    match = review_match_for(client, "R04")  # tip case

    confirmed = client.post(f"/api/matches/{match['id']}/confirm").json()
    assert confirmed["status"] == "confirmed"
    assert confirmed["decided_by"] == "user"
    assert by_name(client)["R04"]["status"] == "matched"

    # Re-running reconciliation never undoes a human decision.
    client.post("/api/reconcile")
    assert client.get(f"/api/matches/{match['id']}").json()["status"] == "confirmed"


def test_reject_is_permanent_and_frees_both_sides(client):
    seed_and_upload_samples(client)
    match = review_match_for(client, "R14")  # gas station

    rejected = client.post(f"/api/matches/{match['id']}/reject").json()
    assert rejected["status"] == "rejected"
    assert by_name(client)["R14"]["status"] == "unmatched"
    txn = rejected["transaction"]
    assert client.get("/api/transactions").json()[0]  # still listed
    statuses = {t["id"]: t["status"] for t in client.get("/api/transactions").json()}
    assert statuses[txn["id"]] == "missing"

    client.post("/api/reconcile")  # never proposed again
    assert by_name(client)["R14"]["status"] == "unmatched"


def test_manual_assignment_of_an_orphan(client):
    seed_and_upload_samples(client)
    orphan = by_name(client)["R16"]
    missing = client.get("/api/transactions", params={"status": "missing"}).json()[0]

    match = client.post(
        "/api/matches", json={"receipt_id": orphan["id"], "transaction_id": missing["id"]}
    ).json()
    assert match["status"] == "confirmed"
    assert match["reasons"][0] == "Assigned manually by a reviewer"
    assert by_name(client)["R16"]["status"] == "matched"

    # A transaction with a confirmed match cannot be assigned again.
    other = by_name(client)["R01"]
    conflict = client.post(
        "/api/matches", json={"receipt_id": other["id"], "transaction_id": missing["id"]}
    )
    assert conflict.status_code == 409


def test_correcting_a_misread_total_auto_matches(client):
    seed_and_upload_samples(client)
    receipt = by_name(client)["R10"]  # blurry receipt, total misread as 35.860
    assert receipt["status"] == "needs_review"

    fixed = client.patch(f"/api/receipts/{receipt['id']}", json={"total": "35680"}).json()
    assert fixed["total"] == "35680.00"
    assert fixed["confidence"]["total"] == 1.0
    assert fixed["edited_by_user"] is True
    assert fixed["status"] == "matched"


def test_receipt_file_is_served(client):
    seed_and_upload_samples(client)
    receipt = by_name(client)["R01"]
    response = client.get(receipt["file_url"])
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == (SAMPLES / receipt["file_name"]).read_bytes()


def test_csv_import_endpoint(client):
    client.post("/api/demo/reset")
    csv = "external_id,posted_date,merchant,amount,currency,cardholder,category\n"
    csv += "TXN-9001,2026-12-14,EXITO,50000,COP,Ana,\nTXN-0001,2026-12-01,DUP,1000,COP,Ana,\n"
    result = client.post(
        "/api/transactions/import", files={"file": ("t.csv", csv.encode(), "text/csv")}
    ).json()
    assert result == {"created": 1, "skipped_duplicates": 1, "errors": []}


def test_not_found_and_conflicts(client):
    assert client.get("/api/receipts/999").status_code == 404
    assert client.post("/api/matches/999/confirm").status_code == 404
    seed_and_upload_samples(client)
    auto = client.get("/api/matches", params={"status": "auto_matched"}).json()[0]
    client.post(f"/api/matches/{auto['id']}/reject")
    assert client.post(f"/api/matches/{auto['id']}/confirm").status_code == 409
