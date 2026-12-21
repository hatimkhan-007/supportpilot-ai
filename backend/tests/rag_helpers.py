"""Shared helpers for RAG tests."""

from tests.conftest import auth_headers
from tests.test_knowledge_bases import kb_url, make_business, make_kb

REFUND = "Our refund policy: you can request a refund within 30 days of purchase with a receipt."
SHIPPING = "Shipping and delivery: standard shipping takes 3 to 5 business days across the country."
PRICING = "Pricing: the premium subscription costs 49 dollars per month, billed monthly."


def ingest(client, business, kb, filename, text, user="alice"):
    response = client.post(
        kb_url(business, f"{kb}/documents"),
        files={"file": (filename, text.encode(), "text/plain")},
        headers=auth_headers(user),
    )
    assert response.status_code == 201, response.text
    return response.json()


def business_with_docs(client, user="alice", name="Acme", docs=None):
    business = make_business(client, user, name)
    kb = make_kb(client, business, user)
    uploaded = [
        ingest(client, business, kb, fname, text, user)
        for fname, text in (docs or {"refunds.txt": REFUND, "shipping.txt": SHIPPING}).items()
    ]
    return business, kb, uploaded
