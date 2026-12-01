from fastapi import FastAPI

app = FastAPI(title="DishFlow API")


@app.get("/health")
def health():
    return {"status": "ok"}