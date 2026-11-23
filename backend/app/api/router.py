from fastapi import APIRouter

from app.api import import_api, problems, taxonomy, techniques

api_router = APIRouter()
api_router.include_router(taxonomy.router, prefix="/taxonomy", tags=["taxonomy"])
api_router.include_router(problems.router, prefix="/problems", tags=["problems"])
api_router.include_router(techniques.router, prefix="/techniques", tags=["techniques"])
api_router.include_router(import_api.router, prefix="/import", tags=["import"])
