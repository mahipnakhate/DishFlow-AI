from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import (  # noqa: F401
    analytics_routes,
    assistant_routes,
    auth,
    auth_routes,
    feedback_models,
    feedback_analysis_routes,
    feedback_routes,
    forecast_routes,
    kitchen_routes,
    models,
    note_routes,
    order_models,
    order_routes,
    password_routes,
    payment_models,
    payment_routes,
    public_routes,
    ratelimit,
    routes,
    staff_routes,
    stock_models,
    stock_routes,
    table_models,
    table_routes,
)
from .database import Base, engine

Base.metadata.create_all(bind=engine)

app = FastAPI(title="DishFlow API")


# This is added BEFORE the CORS middleware on purpose. The last middleware added is
# the outermost one, so CORS headers are still sent on a 429 answer and the browser
# can show the message instead of a vague network error.
@app.middleware("http")
async def limit_public_posts(request: Request, call_next):
    if request.method == "POST" and request.url.path.startswith("/public/"):
        wait = ratelimit.public_posts.allow(ratelimit.client_ip(request))
        if wait > 0:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please wait a moment and try again."},
                headers={"Retry-After": str(int(wait) + 1)},
            )
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=(
        r"^http://(localhost|127\.0\.0\.1|192\.168\.\d{1,3}\.\d{1,3}"
        r"|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
        r"|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}):5173$"
    ),
    allow_methods=["*"],
    allow_headers=["*"],
)

staff_or_owner = [Depends(auth.require_roles("staff", "owner"))]
owner_only = [Depends(auth.require_roles("owner"))]

app.include_router(auth_routes.router)
app.include_router(password_routes.router)
app.include_router(public_routes.router)
app.include_router(note_routes.router)
app.include_router(assistant_routes.router)
app.include_router(table_routes.public_router)
app.include_router(order_routes.public_router)
app.include_router(payment_routes.public_router)
app.include_router(feedback_routes.public_router)
app.include_router(routes.router, dependencies=owner_only)
app.include_router(table_routes.owner_router, dependencies=owner_only)
app.include_router(payment_routes.owner_router, dependencies=owner_only)
app.include_router(feedback_routes.owner_router, dependencies=owner_only)
app.include_router(feedback_analysis_routes.router, dependencies=owner_only)
app.include_router(analytics_routes.router, dependencies=owner_only)
app.include_router(forecast_routes.router, dependencies=owner_only)
app.include_router(stock_routes.router, dependencies=owner_only)
app.include_router(order_routes.staff_router, dependencies=staff_or_owner)
app.include_router(kitchen_routes.router, dependencies=staff_or_owner)
app.include_router(staff_routes.router, dependencies=staff_or_owner)
app.include_router(payment_routes.staff_router, dependencies=staff_or_owner)


@app.get("/health")
def health():
    return {"status": "ok"}