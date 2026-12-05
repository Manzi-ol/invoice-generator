import os
import sqlite3
import tempfile
import unittest

_tmp = tempfile.TemporaryDirectory()
os.environ["INVOICES_DB"] = os.path.join(_tmp.name, "test.db")

from app import app, init_db  # noqa: E402


class InvoiceTests(unittest.TestCase):
    def setUp(self):
        app.testing = True
        self.client = app.test_client()
        init_db()
        with sqlite3.connect(os.environ["INVOICES_DB"]) as connection:
            connection.execute("DELETE FROM invoices")

    def payload(self):
        return {
            "client": "Hope Haven",
            "email": "hello@example.com",
            "issue_date": "2026-12-05",
            "due_date": "2026-12-19",
            "currency": "RWF",
            "items": [
                {"description": "Design", "quantity": 1, "unit_price": 250000},
                {"description": "Hosting", "quantity": 2, "unit_price": 60000},
            ],
            "notes": "Thanks",
        }

    def test_create_computes_total_and_number(self):
        response = self.client.post("/api/invoices", json=self.payload())
        self.assertEqual(response.status_code, 201)
        body = response.get_json()
        self.assertEqual(body["total"], 370000)
        self.assertTrue(body["number"].startswith("INV-2026-"))
        self.assertEqual(body["items"][1]["total"], 120000)

    def test_pdf_download(self):
        created = self.client.post("/api/invoices", json=self.payload()).get_json()
        response = self.client.get(f"/api/invoices/{created['id']}/pdf")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "application/pdf")
        self.assertTrue(response.data.startswith(b"%PDF"))

    def test_mark_paid(self):
        created = self.client.post("/api/invoices", json=self.payload()).get_json()
        response = self.client.patch(f"/api/invoices/{created['id']}", json={"paid": True})
        self.assertTrue(response.get_json()["paid"])

    def test_requires_client(self):
        payload = self.payload()
        payload["client"] = ""
        self.assertEqual(self.client.post("/api/invoices", json=payload).status_code, 400)

    def test_requires_items(self):
        payload = self.payload()
        payload["items"] = []
        self.assertEqual(self.client.post("/api/invoices", json=payload).status_code, 400)

    def test_rejects_negative_prices(self):
        payload = self.payload()
        payload["items"][0]["unit_price"] = -5
        self.assertEqual(self.client.post("/api/invoices", json=payload).status_code, 400)


if __name__ == "__main__":
    unittest.main()