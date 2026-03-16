from fastapi import FastAPI
from contextlib import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware

from .api.v1 import sources, analytics, admin, dashboards
from .api.dependencies import get_db_engine
from .core.config import settings
from .db.registry import create_registry_table
from .db.dashboard_schema import create_dashboard_tables


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = get_db_engine()
    await create_registry_table(engine)
    await create_dashboard_tables(engine)
    yield


app = FastAPI(title="GenBI Backend", lifespan=lifespan)

# Подключение роутеров
app.include_router(sources.router, prefix="/api/v1/sources", tags=["Sources"])
app.include_router(analytics.router, prefix="/api/v1/analytics", tags=["Analytics"])
app.include_router(admin.router, prefix="/api/v1/admin", tags=["Admin"])
app.include_router(dashboards.router, prefix="/api/v1/dashboards", tags=["Dashboards"])

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # для фронта
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
