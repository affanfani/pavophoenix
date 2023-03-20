from fastapi import APIRouter

from .endpoints import (
    hello,
    ping,
    test,
    quote,
    translate,
    translate_pretty,
    application,
)

router = APIRouter()
router.include_router(hello.router, prefix="/hello", tags=["Greeting"])
router.include_router(ping.router, prefix="/ping", tags=["Ping"])
router.include_router(test.router, prefix="/test", tags=["Test"])
router.include_router(quote.router, prefix="/quote", tags=["Quotes"])
router.include_router(translate.router, prefix="/translate", tags=["Translate"])
router.include_router(
    translate_pretty.router, prefix="/translate-pretty", tags=["Translate"]
)
router.include_router(application.router, prefix="/application", tags=["Application"])
