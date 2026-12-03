from fastapi import APIRouter

from app.api import (
    answers,
    documents,
    import_api,
    knowledge,
    papers,
    problems,
    settings_api,
    solve,
    taxonomy,
    techniques,
)

api_router = APIRouter()
api_router.include_router(taxonomy.router, prefix="/taxonomy", tags=["taxonomy"])
api_router.include_router(problems.router, prefix="/problems", tags=["problems"])
api_router.include_router(techniques.router, prefix="/techniques", tags=["techniques"])
api_router.include_router(import_api.router, prefix="/import", tags=["import"])
api_router.include_router(settings_api.router, prefix="/settings", tags=["settings"])
api_router.include_router(documents.router, prefix="/documents", tags=["documents"])
api_router.include_router(knowledge.router, prefix="/knowledge", tags=["knowledge"])
api_router.include_router(solve.router, prefix="/solve", tags=["solve"])
api_router.include_router(papers.router, prefix="/papers", tags=["papers"])
api_router.include_router(answers.router, prefix="", tags=["answers"])
