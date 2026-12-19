from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ProductIn(BaseModel):
    """Shape and rules for product data coming IN from the form.

    This is a *validation schema*, not a database table. The table is
    `models.Product`; this class only describes what a valid submission looks like.
    """

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=255)
    # DECIMAL(10,2) in MySQL: at most 10 digits in total, 2 of them after the point.
    price: Decimal = Field(ge=0, max_digits=10, decimal_places=2, allow_inf_nan=False)
    # Largest value a MySQL INT column can hold.
    quantity: int = Field(ge=0, le=2_147_483_647)
