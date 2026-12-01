from fastapi import FastAPI

from . import models  # noqa: F401  (registers the tables)
from .database import Base, engine
from .routes import router

Base.metadata.create_all(bind=engine)

app = FastAPI(title="DishFlow API")
app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok"}