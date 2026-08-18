from fastapi import APIRouter, HTTPException
from app.schemas import ProductInput, PredictionOutput
from app import model as ml

from llm_scraper.job_queue import enqueue_scraper_job

router = APIRouter()


def _enrich_and_enqueue(result: dict, product: ProductInput) -> None:
    """Enrichit le résultat et met le scraping en file d'attente (traitement séquentiel)."""
    result["product_name"] = product.name
    result["category"]     = product.category_enc
    result["signal"]       = "HIGH_SALES_GROWTH"
    result["growth_rate"]  = product.sales_growth_rate
    result["unit_price"]   = product.unit_price
    result["predicted_units_next_month"] = product.sales_30d

    enqueue_scraper_job(result)


@router.post("/predict", response_model=PredictionOutput)
def predict_product(product: ProductInput):
    try:
        result = ml.predict(product.dict())

        if result.get("decision") == "HIGH_SALES_GROWTH":
            _enrich_and_enqueue(result, product)

        return result

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/predict/batch")
def predict_batch(products: list[ProductInput]):
    results = []
    for p in products:
        try:
            res = ml.predict(p.dict())
            if res.get("decision") == "HIGH_SALES_GROWTH":
                _enrich_and_enqueue(res, p)
            results.append(res)
        except Exception as e:
            results.append({"error": str(e)})
    return results
