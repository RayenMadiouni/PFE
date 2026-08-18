from pydantic import BaseModel
from typing import Optional

class ProductInput(BaseModel):
    name: Optional[str] = None
    unit_price: float
    cost_price: float
    stock_qty: int
    days_of_stock_remaining: float
    sales_7d: float
    sales_30d: float
    sales_90d: float
    rating: float
    review_count: int
    month: int
    margin_pct: float
    sales_growth_rate: float
    category_enc: str
    season_enc: str

class PredictionOutput(BaseModel):
    decision: str
    confiance: float
    recommandation: str