import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import fitz
import numpy as np
from fastapi.testclient import TestClient

import main


def make_pdf(*pages):
    with fitz.open() as pdf:
        for text in pages:
            page = pdf.new_page()
            page.insert_text((50, 70), text)
        return pdf.tobytes()


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)
        self.db = Path(self.enterContext(TemporaryDirectory())) / "test.sqlite3"
        self.enterContext(patch.dict(os.environ, AI_CHAT_DB=str(self.db)))
        model = self.enterContext(patch.object(main, "get_model")).return_value
        model.encode.side_effect = lambda texts: np.ones((len(texts), 4), dtype=np.float32)
        self.llm = self.enterContext(patch.object(main, "query_llm"))

    def upload(self, data):
        return self.client.post("/upload-pdf", files={"file": ("sample.pdf", data, "application/pdf")})

    def ask(self, file_id, question):
        return self.client.post("/chat", json={"file_id": file_id, "message": question})

    def test_page_numbers_survive_blank_pages_and_filename_reuse(self):
        first = self.upload(make_pdf("", "NX-710 holds parcels for six days.")).json()
        second = self.upload(make_pdf("NX-701 holds parcels for nine days.")).json()
        self.assertNotEqual(first["file_id"], second["file_id"])
        self.llm.return_value = '[{"chunk_id":0,"page":99,"quote":"six days"}]'
        result = self.ask(first["file_id"], "How long under NX-710?").json()
        self.assertFalse(result["insufficient_evidence"])
        self.assertEqual(result["response"], "six days")
        self.assertEqual(result["citations"], [{"page": 2, "chunk_id": 0, "quote": "six days"}])
        self.assertTrue(self.ask(second["file_id"], "What is NX-710?").json()["insufficient_evidence"])
        self.llm.assert_awaited_once()

    def test_unverifiable_or_missing_evidence(self):
        doc = self.upload(make_pdf("Hold for sixteen days.")).json()
        for raw in ["[]", "malformed", '[{"chunk_id":8,"quote":"sixteen days"}]',
                    '[{"chunk_id":0,"quote":"six"}]', '[{"chunk_id":0,"quote":"two days"}]']:
            with self.subTest(raw=raw):
                self.llm.return_value = raw
                result = self.ask(doc["file_id"], "What is the deadline?").json()
                self.assertTrue(result["insufficient_evidence"])
                self.assertEqual(result["citations"], [])

    def test_invalid_documents_and_expired_upload(self):
        for data in [b"bad", b"%PDF-bad", make_pdf("")]:
            self.assertEqual(self.upload(data).status_code, 422)
        self.assertEqual(self.ask("unknown", "Who?").status_code, 404)
        self.assertFalse(self.db.exists())
        self.llm.assert_not_awaited()

    def test_session_survives_reopen_and_excludes_other_clients(self):
        file_id = self.upload(make_pdf("East depot.")).json()["file_id"]
        payload = {"file_id": file_id, "message": "Which depot?"}
        with TestClient(main.app) as other:
            self.assertEqual(other.post("/chat", json=payload).status_code, 404)
            other.post("/upload-pdf", files={"file": ("sample.pdf", make_pdf("West depot."))})
            denied = other.post("/chat", json=payload)
            self.assertEqual(denied.status_code, 404)
            self.assertEqual(denied.json(), self.ask("unknown", "Which depot?").json())
        self.llm.assert_not_awaited()
        self.llm.return_value = '[{"chunk_id":0,"quote":"East depot."}]'
        with TestClient(main.app, cookies=self.client.cookies) as reopened:
            self.assertEqual(reopened.post("/chat", json=payload).json()["response"], "East depot.")

    def test_browser_session_expiration_and_cleanup(self):
        from contextlib import closing
        import sqlite3

        self.client.headers["X-Document-Session"] = "a" * 64
        with patch.object(main.documents.time, "time", return_value=1000):
            file_id = self.upload(make_pdf("East depot.")).json()["file_id"]
        self.client.headers["X-Document-Session"] = "b" * 64
        with patch.object(main.documents.time, "time", return_value=1001):
            self.assertEqual(self.ask(file_id, "Which depot?").status_code, 404)
        self.client.headers["X-Document-Session"] = "a" * 64
        self.assertEqual(self.ask(file_id, "Which depot?").status_code, 404)
        self.llm.assert_not_awaited()
        self.upload(make_pdf("West depot."))
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM documents").fetchone()[0], 1)
