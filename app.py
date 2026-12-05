#!/usr/bin/env python3
"""Invoice manager with PDF generation.

Project #39 - Manzi's 100 GitHub Projects Roadmap
"""
from __future__ import annotations

import io
import json
import os
import sqlite3
from datetime import date, datetime
from pathlib import Path

from flask import Flask, g, jsonify, render_template, request, send_file
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

DB_PATH = Path(os.environ.get("INVOICES_DB", "invoices.db"))
app = Flask(__name__)


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exception=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                number TEXT NOT NULL UNIQUE,
                client TEXT NOT NULL,
                email TEXT NOT NULL DEFAULT '',
                issue_date TEXT NOT NULL,
                due_date TEXT NOT NULL,
                currency TEXT NOT NULL DEFAULT 'RWF',
                items TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                paid INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


def parse_items(raw) -> list[dict]:
    if not isinstance(raw, list) or not raw:
        raise ValueError("At least one line item is required")
    items = []
    for entry in raw:
        description = str(entry.get("description", "")).strip()
        try:
            quantity = float(entry.get("quantity", 0))
            unit_price = float(entry.get("unit_price", 0))
        except (TypeError, ValueError):
            raise ValueError("quantity and unit_price must be numbers")
        if not description:
            raise ValueError("Every item needs a description")
        if quantity <= 0 or unit_price < 0:
            raise ValueError("quantity must be positive and unit_price cannot be negative")
        items.append(
            {
                "description": description,
                "quantity": quantity,
                "unit_price": unit_price,
                "total": round(quantity * unit_price, 2),
            }
        )
    return items


def serialize(row: sqlite3.Row) -> dict:
    items = json.loads(row["items"])
    return {
        "id": row["id"],
        "number": row["number"],
        "client": row["client"],
        "email": row["email"],
        "issue_date": row["issue_date"],
        "due_date": row["due_date"],
        "currency": row["currency"],
        "items": items,
        "notes": row["notes"],
        "paid": bool(row["paid"]),
        "total": round(sum(item["total"] for item in items), 2),
    }


def next_number(connection: sqlite3.Connection) -> str:
    year = date.today().year
    count = connection.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]
    return f"INV-{year}-{count + 1:04d}"


def money(amount: float, currency: str) -> str:
    if currency == "RWF":
        return f"{amount:,.0f} RWF"
    return f"{amount:,.2f} {currency}"


def build_pdf(invoice: dict) -> io.BytesIO:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    pdf.setFont("Helvetica-Bold", 24)
    pdf.drawString(20 * mm, height - 26 * mm, "INVOICE")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(20 * mm, height - 34 * mm, invoice["number"])
    pdf.drawRightString(width - 20 * mm, height - 26 * mm, "Manzi")
    pdf.drawRightString(width - 20 * mm, height - 31 * mm, "Kigali, Rwanda")
    pdf.drawRightString(width - 20 * mm, height - 36 * mm, "manzi.dior@gmail.com")

    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(20 * mm, height - 52 * mm, "BILL TO")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(20 * mm, height - 58 * mm, invoice["client"])
    if invoice["email"]:
        pdf.drawString(20 * mm, height - 63 * mm, invoice["email"])

    pdf.drawRightString(width - 20 * mm, height - 58 * mm, "Issued: " + invoice["issue_date"])
    pdf.drawRightString(width - 20 * mm, height - 63 * mm, "Due: " + invoice["due_date"])

    y = height - 78 * mm
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(20 * mm, y, "DESCRIPTION")
    pdf.drawRightString(width - 95 * mm, y, "QTY")
    pdf.drawRightString(width - 60 * mm, y, "UNIT")
    pdf.drawRightString(width - 20 * mm, y, "TOTAL")
    pdf.line(20 * mm, y - 2 * mm, width - 20 * mm, y - 2 * mm)

    pdf.setFont("Helvetica", 9)
    for item in invoice["items"]:
        y -= 8 * mm
        pdf.drawString(20 * mm, y, item["description"][:58])
        pdf.drawRightString(width - 95 * mm, y, f"{item['quantity']:g}")
        pdf.drawRightString(width - 60 * mm, y, f"{item['unit_price']:,.2f}")
        pdf.drawRightString(width - 20 * mm, y, f"{item['total']:,.2f}")
        if y < 40 * mm:
            pdf.showPage()
            y = height - 30 * mm

    y -= 12 * mm
    pdf.line(width - 90 * mm, y, width - 20 * mm, y)
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(width - 90 * mm, y - 8 * mm, "Total")
    pdf.drawRightString(width - 20 * mm, y - 8 * mm, money(invoice["total"], invoice["currency"]))

    if invoice["notes"]:
        pdf.setFont("Helvetica", 9)
        pdf.drawString(20 * mm, 30 * mm, invoice["notes"][:110])

    pdf.setFont("Helvetica", 8)
    pdf.drawString(20 * mm, 15 * mm, "Generated with the Invoice Generator - Project #39 of Manzi's 100 Projects Roadmap")
    pdf.save()
    buffer.seek(0)
    return buffer


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/invoices")
def list_invoices():
    rows = get_db().execute("SELECT * FROM invoices ORDER BY id DESC").fetchall()
    return jsonify([serialize(row) for row in rows])


@app.post("/api/invoices")
def create_invoice():
    data = request.get_json(silent=True) or {}
    client = (data.get("client") or "").strip()
    if not client:
        return jsonify(error="client is required"), 400

    try:
        items = parse_items(data.get("items"))
    except ValueError as error:
        return jsonify(error=str(error)), 400

    issue = data.get("issue_date") or date.today().isoformat()
    due = data.get("due_date") or issue
    try:
        datetime.fromisoformat(issue)
        datetime.fromisoformat(due)
    except ValueError:
        return jsonify(error="dates must be YYYY-MM-DD"), 400

    connection = get_db()
    number = next_number(connection)
    cursor = connection.execute(
        """
        INSERT INTO invoices (number, client, email, issue_date, due_date, currency, items, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            number,
            client,
            (data.get("email") or "").strip(),
            issue,
            due,
            (data.get("currency") or "RWF").upper(),
            json.dumps(items),
            (data.get("notes") or "").strip(),
        ),
    )
    connection.commit()
    row = connection.execute("SELECT * FROM invoices WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return jsonify(serialize(row)), 201


@app.patch("/api/invoices/<int:invoice_id>")
def update_invoice(invoice_id: int):
    data = request.get_json(silent=True) or {}
    connection = get_db()
    row = connection.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    if row is None:
        return jsonify(error="Not found"), 404

    if "paid" in data:
        connection.execute(
            "UPDATE invoices SET paid = ? WHERE id = ?", (1 if data["paid"] else 0, invoice_id)
        )
        connection.commit()

    row = connection.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    return jsonify(serialize(row))


@app.get("/api/invoices/<int:invoice_id>/pdf")
def invoice_pdf(invoice_id: int):
    row = get_db().execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    if row is None:
        return jsonify(error="Not found"), 404
    invoice = serialize(row)
    return send_file(
        build_pdf(invoice),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{invoice['number']}.pdf",
    )


init_db()

if __name__ == "__main__":
    app.run(debug=True)