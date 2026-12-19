from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlencode

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import case, func, or_, select
from pydantic import ValidationError
from sqlalchemy.orm import Session

from database import Base, SessionLocal, engine, ensure_database, get_db
from models import Product
from schemas import ProductIn

BASE_DIR = Path(__file__).resolve().parent
LOW_STOCK_LIMIT = 10
SORTABLE = {"id", "name", "price", "quantity"}
FIELD_LABELS = {"name": "Name", "description": "Description", "price": "Price", "quantity": "Quantity"}


def seed(db: Session) -> None:
    if db.scalar(select(func.count(Product.id))):
        return
    db.add_all(
        [
            Product(name="Phone", description="A smartphone", price=699.99, quantity=50),
            Product(name="Laptop", description="A powerful laptop", price=999.99, quantity=30),
            Product(name="Pen", description="A blue ink pen", price=1.99, quantity=100),
            Product(name="Table", description="A wooden table", price=199.99, quantity=6),
        ]
    )
    db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_database()
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed(db)
    yield


app = FastAPI(title="StockRoom", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


def parse_product(name: str, description: str, price: str, quantity: str):
    """Validate raw form text with the ProductIn schema.

    Returns (clean_values, errors): clean_values is a dict ready for Product(**values),
    errors is a list of readable messages (empty when the data is valid).
    """
    try:
        product = ProductIn.model_validate(
            {"name": name, "description": description, "price": price, "quantity": quantity}
        )
    except ValidationError as exc:
        errors = [
            f"{FIELD_LABELS.get(err['loc'][0], err['loc'][0])}: {err['msg']}"
            for err in exc.errors()
        ]
        return None, errors
    return product.model_dump(), []


def render_index(
    request: Request,
    db: Session,
    q: str = "",
    sort: str = "id",
    order: str = "asc",
    editing: Product | None = None,
    form: dict | None = None,
    errors: list[str] | None = None,
    status_code: int = 200,
):
    if sort not in SORTABLE:
        sort = "id"
    order = "desc" if order == "desc" else "asc"

    stmt = select(Product)
    if q.strip():
        like = f"%{q.strip()}%"
        conditions = [Product.name.ilike(like), Product.description.ilike(like)]
        if q.strip().isdigit():
            conditions.append(Product.id == int(q.strip()))
        stmt = stmt.where(or_(*conditions))
    column = getattr(Product, sort)
    stmt = stmt.order_by(column.desc() if order == "desc" else column.asc(), Product.id)
    products = db.scalars(stmt).all()

    stats = db.execute(
        select(
            func.count(Product.id),
            func.coalesce(func.sum(Product.quantity), 0),
            func.coalesce(func.sum(Product.price * Product.quantity), 0.0),
            func.coalesce(
                func.sum(case((Product.quantity <= LOW_STOCK_LIMIT, 1), else_=0)), 0
            ),
        )
    ).one()

    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "products": products,
            "q": q,
            "sort": sort,
            "order": order,
            "editing": editing,
            "form": form or {},
            "errors": errors or [],
            "msg": request.query_params.get("msg", ""),
            "stats": {
                "products": stats[0],
                "units": stats[1],
                "value": stats[2],
                "low": stats[3],
            },
            "low_limit": LOW_STOCK_LIMIT,
        },
        status_code=status_code,
    )


@app.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    q: str = "",
    sort: str = "id",
    order: str = "asc",
    edit: int | None = None,
    db: Session = Depends(get_db),
):
    editing = db.get(Product, edit) if edit else None
    return render_index(request, db, q, sort, order, editing=editing)


@app.post("/products")
def create_product(
    request: Request,
    name: str = Form(""),
    description: str = Form(""),
    price: str = Form("0"),
    quantity: str = Form("0"),
    db: Session = Depends(get_db),
):
    values, errors = parse_product(name, description, price, quantity)
    if errors:
        return render_index(
            request,
            db,
            form={"name": name, "description": description, "price": price, "quantity": quantity},
            errors=errors,
            status_code=422,
        )
    db.add(Product(**values))
    db.commit()
    return RedirectResponse("/?" + urlencode({"msg": f"Added “{values['name']}”."}), status_code=303)


@app.post("/products/{product_id}/update")
def update_product(
    product_id: int,
    request: Request,
    name: str = Form(""),
    description: str = Form(""),
    price: str = Form("0"),
    quantity: str = Form("0"),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    values, errors = parse_product(name, description, price, quantity)
    if errors:
        return render_index(
            request,
            db,
            editing=product,
            form={"name": name, "description": description, "price": price, "quantity": quantity},
            errors=errors,
            status_code=422,
        )
    for key, value in values.items():
        setattr(product, key, value)
    db.commit()
    return RedirectResponse("/?" + urlencode({"msg": f"Updated “{product.name}”."}), status_code=303)


@app.get("/products/{product_id}/delete", response_class=HTMLResponse)
def confirm_delete(product_id: int, request: Request, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return templates.TemplateResponse(request, "confirm_delete.html", {"product": product})


@app.post("/products/{product_id}/delete")
def delete_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    name = product.name
    db.delete(product)
    db.commit()
    return RedirectResponse("/?" + urlencode({"msg": f"Deleted “{name}”."}), status_code=303)
