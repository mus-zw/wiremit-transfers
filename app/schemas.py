"""Request and response models (Pydantic v2).

JSON uses camelCase (customerId); Python uses snake_case (customer_id).
"""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, StrictInt
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class CreateTransferRequest(CamelModel):
    customer_id: StrictInt = Field(gt=0)
    recipient_id: StrictInt = Field(gt=0)
    # Accepts a JSON number (100.5) or string ("100.50"). Rejects more than
    # 2 decimal places, so 10.001 is an error rather than silently rounded.
    amount: Decimal = Field(ge=10, le=1000, decimal_places=2)


class TransferOut(CamelModel):
    id: int
    customer_id: int
    recipient_id: int
    # Decimals serialise as JSON strings ("3.00") so no precision is lost.
    amount: Decimal
    fee: Decimal
    total: Decimal
    status: str
    created_at: datetime
