# StockRoom: FastAPI + MySQL inventory app (no JavaScript)

A server-rendered product inventory tracker. All interaction (add, edit, delete,
search, sort) uses plain HTML forms and links, handled by FastAPI + Jinja2.
Data is stored in **MySQL**. The database and `products` table are created on
first run, with 4 sample products.

## Run it

1. Make sure MySQL is running and you know a user/password that can create databases.
2. Set the connection (defaults: `root`, empty password, `localhost:3306`, db `stockroom`):

```bash
# Linux / macOS
export DB_USER=root DB_PASSWORD=your_mysql_password

# Windows PowerShell
$env:DB_USER="root"; $env:DB_PASSWORD="your_mysql_password"
```

3. Install and start:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000 (API docs at http://localhost:8000/docs).

Other variables: `DB_HOST`, `DB_PORT`, `DB_NAME` (see `.env.example`).

## Features

- Add / edit / delete products (delete has a confirmation page, no JS `confirm()`)
- Search by id, name or description
- Click column headers to sort (ID, Name, Price, Qty); search and sort combine
- Stats: product count, units in stock, inventory value, low-stock count
- Server-side validation with a **Pydantic** model (`app/schemas.py`) and friendly error messages

## Structure

```
app/
  main.py          routes + validation
  database.py      MySQL connection (SQLAlchemy + PyMySQL)
  models.py        Product database table (SQLAlchemy)
  schemas.py       ProductIn validation schema (Pydantic)
  templates/       base.html, index.html, confirm_delete.html
  static/style.css all styling
```
