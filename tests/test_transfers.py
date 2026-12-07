"""Endpoint tests. Fixture data (see conftest.py):
customer 1 owns recipient 1, customer 2 owns recipient 2, customer 3 has nothing.
"""

import pytest


def create(client, customer_id=1, recipient_id=1, amount="100.00"):
    return client.post(
        "/transfers",
        json={"customerId": customer_id, "recipientId": recipient_id, "amount": amount},
    )


# ---------- POST /transfers ----------

def test_create_transfer_returns_201_with_exact_fee_and_total(client):
    response = create(client, amount="100.00")
    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["customerId"] == 1
    assert body["recipientId"] == 1
    assert body["amount"] == "100.00"
    assert body["fee"] == "3.00"
    assert body["total"] == "103.00"
    assert body["status"] == "PENDING"
    assert body["createdAt"].endswith(("Z", "+00:00"))


def test_create_applies_minimum_fee_and_accepts_json_number(client):
    response = create(client, amount=10)
    assert response.status_code == 201
    assert response.json()["fee"] == "2.00"
    assert response.json()["total"] == "12.00"


@pytest.mark.parametrize("amount", ["9.99", "1000.01", 0, -5, "abc", "10.001", None, True])
def test_create_rejects_invalid_amount_with_400(client, amount):
    response = create(client, amount=amount)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["details"][0]["field"] == "amount"


def test_create_accepts_boundaries(client):
    assert create(client, amount="10.00").status_code == 201
    assert create(client, amount="1000.00").status_code == 201


def test_create_rejects_missing_field(client):
    response = client.post("/transfers", json={"customerId": 1, "amount": "50.00"})
    assert response.status_code == 400
    assert response.json()["error"]["details"][0]["field"] == "recipientId"


@pytest.mark.parametrize(
    "payload",
    [
        {"customerId": "1", "recipientId": 1, "amount": "50.00"},   # string id
        {"customerId": 1.5, "recipientId": 1, "amount": "50.00"},   # float id
        {"customerId": 0, "recipientId": 1, "amount": "50.00"},     # not positive
        {"customerId": 1, "recipientId": [1], "amount": "50.00"},   # list
    ],
)
def test_create_rejects_wrong_types(client, payload):
    assert client.post("/transfers", json=payload).status_code == 400


def test_create_rejects_non_json_body(client):
    response = client.post("/transfers", content="not json", headers={"Content-Type": "application/json"})
    assert response.status_code == 400


def test_create_rejects_unknown_customer(client):
    response = create(client, customer_id=999)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "CUSTOMER_NOT_FOUND"


def test_create_rejects_recipient_of_another_customer(client):
    # Recipient 2 belongs to customer 2, not customer 1.
    response = create(client, customer_id=1, recipient_id=2)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "RECIPIENT_NOT_FOUND"


def test_create_rejects_unknown_recipient_with_same_message(client):
    missing = create(client, customer_id=1, recipient_id=999).json()["error"]
    foreign = create(client, customer_id=1, recipient_id=2).json()["error"]
    assert missing == foreign


# ---------- GET /transfers/{id} ----------

def test_get_transfer(client):
    created = create(client).json()
    response = client.get(f"/transfers/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_get_missing_transfer_returns_404(client):
    response = client.get("/transfers/999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TRANSFER_NOT_FOUND"


@pytest.mark.parametrize("bad_id", ["abc", "1.5", "0", "99999999999999999999"])
def test_get_transfer_with_invalid_id_returns_400(client, bad_id):
    assert client.get(f"/transfers/{bad_id}").status_code == 400


# ---------- PATCH /transfers/{id}/cancel ----------

def test_cancel_pending_then_cancel_again(client):
    transfer_id = create(client).json()["id"]

    first = client.patch(f"/transfers/{transfer_id}/cancel")
    assert first.status_code == 200
    assert first.json()["status"] == "CANCELLED"

    second = client.patch(f"/transfers/{transfer_id}/cancel")
    assert second.status_code == 409
    error = second.json()["error"]
    assert error["code"] == "TRANSFER_NOT_CANCELLABLE"
    assert "CANCELLED" in error["message"]


def test_cancel_paid_transfer_returns_409(client, db):
    transfer_id = create(client).json()["id"]
    db.execute("UPDATE transfers SET status = 'PAID' WHERE id = %s", (transfer_id,))

    response = client.patch(f"/transfers/{transfer_id}/cancel")
    assert response.status_code == 409
    assert "PAID" in response.json()["error"]["message"]
    assert client.get(f"/transfers/{transfer_id}").json()["status"] == "PAID"


def test_cancel_missing_transfer_returns_404(client):
    response = client.patch("/transfers/999/cancel")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TRANSFER_NOT_FOUND"


# ---------- GET /customers/{id}/transfers ----------

def test_list_is_newest_first(client, db):
    ids = [create(client, amount=a).json()["id"] for a in ("10.00", "20.00", "30.00")]
    # Give them clearly different times: the first created is the newest.
    db.execute("UPDATE transfers SET created_at = now() - interval '1 hour' WHERE id = %s", (ids[1],))
    db.execute("UPDATE transfers SET created_at = now() - interval '2 hours' WHERE id = %s", (ids[2],))

    response = client.get("/customers/1/transfers")
    assert response.status_code == 200
    assert [t["id"] for t in response.json()] == [ids[0], ids[1], ids[2]]


def test_list_breaks_ties_by_id(client, db):
    create(client)
    create(client)
    db.execute("UPDATE transfers SET created_at = '2026-01-01T00:00:00Z'")
    assert [t["id"] for t in client.get("/customers/1/transfers").json()] == [2, 1]


def test_list_filters_by_status_case_insensitive(client):
    keep = create(client).json()["id"]
    cancelled = create(client).json()["id"]
    client.patch(f"/transfers/{cancelled}/cancel")

    pending = client.get("/customers/1/transfers?status=pending").json()
    assert [t["id"] for t in pending] == [keep]

    only_cancelled = client.get("/customers/1/transfers?status=CANCELLED").json()
    assert [t["id"] for t in only_cancelled] == [cancelled]


def test_list_only_returns_that_customers_transfers(client):
    create(client, customer_id=1, recipient_id=1)
    create(client, customer_id=2, recipient_id=2)
    transfers = client.get("/customers/2/transfers").json()
    assert [t["customerId"] for t in transfers] == [2]


def test_list_invalid_status_returns_400(client):
    response = client.get("/customers/1/transfers?status=DONE")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_STATUS"


def test_list_unknown_customer_returns_404(client):
    response = client.get("/customers/999/transfers")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "CUSTOMER_NOT_FOUND"


def test_list_customer_with_no_transfers_returns_empty_list(client):
    response = client.get("/customers/3/transfers")
    assert response.status_code == 200
    assert response.json() == []
