from pathlib import Path

from app.models.document_chunk import DocumentChunk
from app.services.file_storage import upload_root
from tests.conftest import auth_headers
from tests.helpers import make_docx, make_pdf
from tests.test_knowledge_bases import DOCX_MIME, kb_url, make_business, make_kb

LONG_TEXT = " ".join(f"Refund rule {i}: items can be returned within 30 days." for i in range(120))


def doc_url(business, kb, suffix=""):
    return kb_url(business, f"{kb}/documents{suffix}")


def upload(client, business, kb, name, data, mime, user="alice"):
    return client.post(
        doc_url(business, kb),
        files={"file": (name, data, mime)},
        headers=auth_headers(user),
    )


def setup(client, user="alice"):
    business = make_business(client, user)
    return business, make_kb(client, business, user)


def stored_files():
    return [p for p in upload_root().rglob("*") if p.is_file()]


# ------------------------------------------------------------------ happy paths


def test_upload_txt_is_processed_into_chunks(client, db_session):
    business, kb = setup(client)
    response = upload(client, business, kb, "policy.txt", LONG_TEXT.encode(), "text/plain")
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "ready"
    assert body["chunk_count"] > 1
    assert body["original_filename"] == "policy.txt"
    assert body["business_id"] == business
    assert "storage_path" not in body
    rows = db_session.query(DocumentChunk).filter_by(document_id=body["id"]).all()
    assert len(rows) == body["chunk_count"]
    assert {r.business_id for r in rows} == {business}


def test_upload_pdf_and_docx(client):
    business, kb = setup(client)
    pdf = upload(client, business, kb, "a.pdf", make_pdf("Opening hours are 9 to 5"), "application/pdf")
    docx = upload(client, business, kb, "b.docx", make_docx(["Shipping takes 3 days"]), DOCX_MIME)
    assert pdf.json()["status"] == "ready" and docx.json()["status"] == "ready"


def test_content_type_may_include_charset(client):
    business, kb = setup(client)
    response = upload(client, business, kb, "a.txt", b"hello world", "text/plain; charset=utf-8")
    assert response.status_code == 201


def test_list_get_and_chunks(client):
    business, kb = setup(client)
    doc = upload(client, business, kb, "a.txt", LONG_TEXT.encode(), "text/plain").json()
    listed = client.get(doc_url(business, kb), headers=auth_headers()).json()
    assert [d["id"] for d in listed] == [doc["id"]]
    assert client.get(doc_url(business, kb, f"/{doc['id']}"), headers=auth_headers()).status_code == 200
    chunks = client.get(doc_url(business, kb, f"/{doc['id']}/chunks?limit=2"), headers=auth_headers()).json()
    assert [c["chunk_index"] for c in chunks] == [0, 1]
    assert client.get(kb_url(business, kb), headers=auth_headers()).json()["document_count"] == 1


# ------------------------------------------------------------- upload validation


def test_rejects_unsupported_extension(client):
    business, kb = setup(client)
    response = upload(client, business, kb, "malware.exe", b"MZ...", "application/octet-stream")
    assert response.status_code == 415
    assert stored_files() == []


def test_rejects_mime_type_mismatch(client):
    business, kb = setup(client)
    assert upload(client, business, kb, "a.pdf", make_pdf(), "text/plain").status_code == 415


def test_rejects_content_that_does_not_match_extension(client):
    business, kb = setup(client)
    fake_pdf = upload(client, business, kb, "a.pdf", b"just some text", "application/pdf")
    fake_docx = upload(client, business, kb, "a.docx", b"not a zip", DOCX_MIME)
    binary_txt = upload(client, business, kb, "a.txt", b"abc\x00\x01def", "text/plain")
    assert [r.status_code for r in (fake_pdf, fake_docx, binary_txt)] == [422, 422, 422]
    assert stored_files() == []
    assert client.get(doc_url(business, kb), headers=auth_headers()).json() == []


def test_rejects_zip_that_is_not_a_docx(client):
    import io
    import zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("hello.txt", "hi")
    business, kb = setup(client)
    assert upload(client, business, kb, "a.docx", buffer.getvalue(), DOCX_MIME).status_code == 422


def test_rejects_oversized_file_and_leaves_nothing_behind(client):
    business, kb = setup(client)  # test limit is 1 MB
    response = upload(client, business, kb, "big.txt", b"a" * (1024 * 1024 + 1), "text/plain")
    assert response.status_code == 413
    assert stored_files() == []


def test_rejects_empty_file(client):
    business, kb = setup(client)
    assert upload(client, business, kb, "empty.txt", b"", "text/plain").status_code == 422


def test_missing_file_field_is_422(client):
    business, kb = setup(client)
    assert client.post(doc_url(business, kb), headers=auth_headers()).status_code == 422


def test_filename_cannot_control_storage_location(client, db_session):
    business, kb = setup(client)
    response = upload(client, business, kb, "../../../evil.txt", b"harmless text", "text/plain")
    assert response.status_code == 201
    assert response.json()["original_filename"] == "evil.txt"
    (path,) = stored_files()
    assert path.is_relative_to(upload_root() / str(business))
    assert path.stem != "evil"


# --------------------------------------------------------------- failed processing


def test_scanned_pdf_is_stored_as_failed_with_a_reason(client):
    business, kb = setup(client)
    response = upload(client, business, kb, "scan.pdf", make_pdf(None), "application/pdf")
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "failed"
    assert "No text" in body["error_message"]
    assert body["chunk_count"] == 0


def test_reprocess_recovers_a_document(client, db_session):
    business, kb = setup(client)
    doc = upload(client, business, kb, "a.txt", LONG_TEXT.encode(), "text/plain").json()
    again = client.post(doc_url(business, kb, f"/{doc['id']}/reprocess"), headers=auth_headers())
    assert again.status_code == 200 and again.json()["status"] == "ready"
    # Chunks were replaced, not duplicated.
    assert db_session.query(DocumentChunk).filter_by(document_id=doc["id"]).count() == doc["chunk_count"]


def test_reprocess_of_missing_file_fails_gracefully(client):
    business, kb = setup(client)
    doc = upload(client, business, kb, "a.txt", b"some text here", "text/plain").json()
    for path in stored_files():
        path.unlink()
    response = client.post(doc_url(business, kb, f"/{doc['id']}/reprocess"), headers=auth_headers())
    assert response.status_code == 200
    assert response.json()["status"] == "failed"
    assert response.json()["error_message"]


# ------------------------------------------------------------------------ deletion


def test_delete_document_removes_chunks_and_file(client, db_session):
    business, kb = setup(client)
    doc = upload(client, business, kb, "a.txt", LONG_TEXT.encode(), "text/plain").json()
    assert len(stored_files()) == 1
    assert client.delete(doc_url(business, kb, f"/{doc['id']}"), headers=auth_headers()).status_code == 204
    assert db_session.query(DocumentChunk).filter_by(document_id=doc["id"]).count() == 0
    assert stored_files() == []
    assert client.get(doc_url(business, kb, f"/{doc['id']}"), headers=auth_headers()).status_code == 404


def test_delete_knowledge_base_cascades_to_documents(client, db_session):
    business, kb = setup(client)
    upload(client, business, kb, "a.txt", LONG_TEXT.encode(), "text/plain")
    assert client.delete(kb_url(business, kb), headers=auth_headers()).status_code == 204
    assert db_session.query(DocumentChunk).count() == 0
    assert stored_files() == []


def test_delete_business_removes_all_documents_and_files(client, db_session):
    business, kb = setup(client)
    upload(client, business, kb, "a.txt", LONG_TEXT.encode(), "text/plain")
    assert client.delete(f"/api/v1/businesses/{business}", headers=auth_headers()).status_code == 204
    assert db_session.query(DocumentChunk).count() == 0
    assert stored_files() == []


# ------------------------------------------------------------------------ isolation


def test_other_user_cannot_touch_documents(client):
    business, kb = setup(client, "alice")
    doc = upload(client, business, kb, "a.txt", b"secret pricing", "text/plain").json()
    bob = auth_headers("bob")
    assert upload(client, business, kb, "b.txt", b"x y z", "text/plain", user="bob").status_code == 404
    assert client.get(doc_url(business, kb), headers=bob).status_code == 404
    assert client.get(doc_url(business, kb, f"/{doc['id']}"), headers=bob).status_code == 404
    assert client.get(doc_url(business, kb, f"/{doc['id']}/chunks"), headers=bob).status_code == 404
    assert client.delete(doc_url(business, kb, f"/{doc['id']}"), headers=bob).status_code == 404
    assert client.post(doc_url(business, kb, f"/{doc['id']}/reprocess"), headers=bob).status_code == 404


def test_document_not_reachable_through_a_different_knowledge_base(client):
    business, kb1 = setup(client)
    kb2 = make_kb(client, business, title="Other")
    doc = upload(client, business, kb1, "a.txt", b"hello there", "text/plain").json()
    assert client.get(doc_url(business, kb2, f"/{doc['id']}"), headers=auth_headers()).status_code == 404


def test_stored_files_are_grouped_per_business(client):
    one, kb_one = setup(client)
    two = make_business(client, name="Second")
    kb_two = make_kb(client, two)
    upload(client, one, kb_one, "a.txt", b"first business", "text/plain")
    upload(client, two, kb_two, "b.txt", b"second business", "text/plain")
    parents = {Path(p).parent.name for p in stored_files()}
    assert parents == {str(one), str(two)}
