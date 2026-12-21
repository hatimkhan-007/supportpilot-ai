from datetime import datetime, timedelta, timezone

from app.models.conversation import Conversation
from tests.chat_helpers import new_chat, say, start
from tests.conftest import auth_headers
from tests.inbox_helpers import chat_with, conv_id, inbox, listing, names
from tests.team_helpers import add_agent


def test_empty_conversations_are_hidden_from_the_inbox(client):
    business, slug, _ = new_chat(client)  # started, nobody wrote anything
    assert listing(client, business) == {"items": [], "total": 0, "limit": 25, "offset": 0}


def test_list_shows_summary_fields(client, ai_services):
    business, slug, _ = new_chat(client)
    ai_services.llm._reply = "Refunds within 30 days [1]."
    chat_with(client, slug, "What is your refund policy?", "Sam")
    (item,) = listing(client, business)["items"]
    assert item["customer_name"] == "Sam"
    assert (item["status"], item["handler"], item["assigned_to"]) == ("open", "ai", None)
    assert item["message_count"] == 2
    assert item["last_message"]["role"] == "ai"
    assert item["last_message"]["preview"] == "Refunds within 30 days [1]."
    assert (item["awaiting_human"], item["needs_attention"]) == (False, False)


def test_list_is_newest_activity_first(client, db_session):
    business, slug, _ = new_chat(client)
    chat_with(client, slug, "refund policy", "First")
    chat_with(client, slug, "refund policy", "Second")
    chat_with(client, slug, "refund policy", "Third")
    now = datetime.now(timezone.utc)
    for name, minutes in (("First", 0), ("Second", 30), ("Third", 10)):  # Second is most recent
        db_session.query(Conversation).filter_by(customer_name=name).one().last_message_at = now + timedelta(minutes=minutes)
    db_session.commit()
    assert names(listing(client, business)) == ["Second", "Third", "First"]


def test_pagination(client):
    business, slug, _ = new_chat(client)
    for i in range(5):
        chat_with(client, slug, "refund policy", f"Customer {i}")
    page = listing(client, business, limit=2, offset=2)
    assert (page["total"], page["limit"], page["offset"], len(page["items"])) == (5, 2, 2, 2)
    seen = [i["id"] for p in (0, 2, 4) for i in listing(client, business, limit=2, offset=p)["items"]]
    assert len(seen) == len(set(seen)) == 5
    assert client.get(inbox(business), params={"limit": 0}, headers=auth_headers()).status_code == 422


def test_filter_by_status_and_handler(client, db_session):
    business, slug, _ = new_chat(client)
    a = chat_with(client, slug, "refund policy", "Answered")
    b = chat_with(client, slug, "zebra grooming please", "Unanswered")  # falls back -> pending
    assert names(listing(client, business, status="pending")) == ["Unanswered"]
    assert names(listing(client, business, status="open")) == ["Answered"]
    assert listing(client, business, status="resolved")["total"] == 0
    conv = db_session.query(Conversation).filter_by(customer_name="Answered").one()
    conv.handler = "human"
    db_session.commit()
    assert names(listing(client, business, handler="human")) == ["Answered"]
    assert names(listing(client, business, handler="ai")) == ["Unanswered"]


def test_invalid_filters_are_rejected(client):
    business, _, _ = new_chat(client)
    for params in ({"status": "bogus"}, {"handler": "robot"}, {"limit": 101}, {"offset": -1}, {"search": "x" * 101}):
        response = client.get(inbox(business), params=params, headers=auth_headers())
        assert response.status_code == 422, params


def test_search_matches_name_email_and_message_text(client):
    business, slug, _ = new_chat(client)
    chat_with(client, slug, "What is your refund policy?", "Alice Wonder")
    created = start(client, slug, customer_name="Bob", customer_email="bob.builder@example.com").json()
    say(client, created, "shipping delivery days")
    assert names(listing(client, business, search="wonder")) == ["Alice Wonder"]
    assert names(listing(client, business, search="BUILDER@EXAMPLE")) == ["Bob"]
    assert names(listing(client, business, search="delivery")) == ["Bob"]
    assert listing(client, business, search="nonexistent-term")["total"] == 0
    assert listing(client, business, search="  ")["total"] == 2


def test_search_treats_wildcards_literally(client, ai_services):
    business, slug, _ = new_chat(client)
    ai_services.llm._reply = "ok [1]"
    chat_with(client, slug, "refund policy: 100% satisfaction", "Percent")
    chat_with(client, slug, "refund policy: 100 days", "Plain")
    chat_with(client, slug, "refund policy: under_score rule", "Underscore")
    assert names(listing(client, business, search="100%")) == ["Percent"]
    assert names(listing(client, business, search="under_score")) == ["Underscore"]
    assert listing(client, business, search="%")["total"] == 1  # only the literal percent sign
    assert listing(client, business, search="_")["total"] == 1


def test_counts(client, db_session):
    business, slug, _ = new_chat(client)
    chat_with(client, slug, "refund policy", "One")
    chat_with(client, slug, "zebra grooming please", "Two")
    chat_with(client, slug, "refund policy", "Three")
    done = db_session.query(Conversation).filter_by(customer_name="Three").one()
    done.status = "resolved"
    db_session.commit()
    counts = client.get(inbox(business, "counts"), headers=auth_headers()).json()
    assert counts == {"open": 1, "pending": 1, "resolved": 1, "total": 3, "human_handled": 0}


def test_detail_includes_messages_sources_and_flags(client, db_session, ai_services):
    business, slug, _ = new_chat(client)
    ai_services.llm._reply = "Within 30 days [1]."
    created = chat_with(client, slug, "What is your refund policy?", "Sam")
    cid = conv_id(db_session, created)
    detail = client.get(inbox(business, cid), headers=auth_headers()).json()
    assert [m["role"] for m in detail["messages"]] == ["customer", "ai"]
    assert detail["messages"][1]["sources"][0]["filename"] == "refunds.txt"
    assert detail["messages"][1]["grounded"] is True
    assert detail["customer_name"] == "Sam" and detail["message_count"] == 2


def test_unknown_and_foreign_conversations_are_404(client, db_session):
    business, slug, _ = new_chat(client, name="Mine")
    other_business, other_slug, _ = new_chat(client, name="Other")
    theirs = chat_with(client, other_slug, "refund policy", "Elsewhere")
    foreign_id = conv_id(db_session, theirs)
    assert client.get(inbox(business, 9999), headers=auth_headers()).status_code == 404
    # Same owner, but the conversation belongs to another of their businesses.
    assert client.get(inbox(business, foreign_id), headers=auth_headers()).status_code == 404
    assert client.get(inbox(other_business, foreign_id), headers=auth_headers()).status_code == 200


def test_assignee_options_are_the_owner_and_active_agents_only(client):
    business, _, _ = new_chat(client)
    add_agent(client, business, "agnes")
    from tests.team_helpers import invite

    invite(client, business, "Still Pending")
    options = client.get(inbox(business, "assignees"), headers=auth_headers()).json()
    assert [(o["role"], o["name"]) for o in options] == [("owner", "Alice"), ("agent", "Agnes")]
