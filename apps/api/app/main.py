from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import dialogue, experiments, health, llm, overview, results, runs, scenes


app = FastAPI(
    title="Campus MAS Platform API",
    version="0.1.0",
    description="Backend service for a campus multi-agent simulation platform.",
)


@app.get("/")
def root() -> dict[str, str]:
    return {
        "message": "Campus MAS Platform API is running.",
        "health": "/api/health",
        "docs": "/docs",
    }


@app.get("/health")
def root_health() -> dict[str, str]:
    return {"status": "ok", "service": "campus-mas-api"}


@app.get("/api")
def api_root() -> dict[str, str]:
    return {
        "message": "Campus MAS API root",
        "health": "/api/health",
        "overview": "/api/overview",
        "docs": "/docs",
    }

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(overview.router, prefix="/api", tags=["overview"])
app.include_router(scenes.router, prefix="/api", tags=["scenes"])
app.include_router(experiments.router, prefix="/api", tags=["experiments"])
app.include_router(dialogue.router, prefix="/api", tags=["dialogue"])
app.include_router(llm.router, prefix="/api", tags=["llm"])
app.include_router(runs.router, prefix="/api", tags=["runs"])
app.include_router(results.router, prefix="/api", tags=["results"])
