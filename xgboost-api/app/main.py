from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routes.predict import router
from app.routes.validations import router as validations_router
from app.routes.product_vision import router as product_vision_router

app = FastAPI(
    title="XGBoost E-commerce API",
    description="API de recommandation : HIGH_SALES_GROWTH / INCREASE_STOCK / PUT_ON_PROMOTION",
    version="1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1")
app.include_router(validations_router, prefix="/api/v1")
app.include_router(product_vision_router, prefix="/api/v1")

@app.get("/")
def root():
    return {"message": "XGBoost API opérationnelle"}

@app.get("/health")
def health():
    return {"status": "ok"}