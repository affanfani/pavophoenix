from fastapi import APIRouter

from .endpoints import hello, quote

router = APIRouter()
router.include_router(hello.router, prefix="/hello", tags=["Greeting"])
router.include_router(quote.router, prefix="/quote", tags=["Quotes"])
