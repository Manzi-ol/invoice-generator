# Invoice Generator

> Project #39 - [Manzi's 100 GitHub Projects Roadmap](https://github.com/Manzi-ol)

Create an invoice, add line items, and download a clean PDF. Built with Flask,
SQLite and ReportLab.

## Features

- Create invoices with client details, dates, currency and line items
- Automatic invoice numbers (`INV-2026-0001`)
- Line-item totals computed server-side
- Mark invoices as paid
- Download a paginated PDF with totals
- List view with status and amount
- Validation for client, dates and items

## Install and run

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
source .venv/bin/activate      # macOS / Linux
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000.

## API

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/invoices` | List invoices with totals |
| `POST` | `/api/invoices` | Create an invoice |
| `PATCH` | `/api/invoices/<id>` | Mark `{paid: true}` |
| `GET` | `/api/invoices/<id>/pdf` | Download the PDF |

Create payload:

```json
{
  "client": "Hope Haven",
  "email": "hello@example.com",
  "issue_date": "2026-12-05",
  "due_date": "2026-12-19",
  "currency": "RWF",
  "items": [
    { "description": "Website design", "quantity": 1, "unit_price": 250000 },
    { "description": "Hosting (1 year)", "quantity": 1, "unit_price": 120000 }
  ],
  "notes": "Thank you for your business."
}
```

## Money handling

Totals are computed from quantity times unit price and rounded to two decimals.
The PDF uses the same numbers as the API, so the document and the JSON never
disagree.

## Test

```bash
python -m unittest -v
```

## Layout

| File | Purpose |
|------|---------|
| `app.py` | Models, API and PDF builder |
| `templates/index.html` | Invoice UI |
| `static/style.css` | Styling |
| `test_app.py` | Tests |

---

Built by [Manzi](https://github.com/Manzi-ol) - Phase 2: Real Projects.

## Deploy

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Manzi-ol/invoice-generator)

The repo ships a `render.yaml` blueprint, a `Procfile`, and a `Dockerfile`, so it can run on any container host:

```bash
docker build -t invoice-generator .
docker run -p 8000:8000 -e PORT=8000 invoice-generator
```
