import json
import os

from psycopg.rows import dict_row
from app.utils import db, logging

from ..middleware.oauth import require_scopes

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse

from ..exceptions.exceptions import BadRequestException, InternalException, HTTPException

from .bodydata.response.heartbeat import HeartbeatResponse

logger = logging.Logger(level=os.environ.get("ENV", "LOCAL"))

router = APIRouter()

@router.get("/", include_in_schema=False)
@router.get("", include_in_schema=False)
async def check_heartbeat(
    _=Depends(require_scopes(["check:heartbeat"]))
):
    status = "active"
    db_connectivity = False
    query_success = False

    try:
        logger.info("Checking heartbeat")
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute("SELECT 1 as result")
                result = await cursor.fetchone()
                if (result['result'] == 1):
                    query_success = True
                db_connectivity = True
                logger.info("Successfully checked heartbeat")
    except Exception as e:
        db_connectivity = False
        query_success = False
        logger.error(f"Error occurred while checking heartbeat: {str(e)}")

    if not db_connectivity or not query_success:
        logger.error("DB Service Unavailable")
        raise HTTPException(status_code=503, detail="DB Service Unavailable")
    
    response_body = HeartbeatResponse(
        status=status,
        db_connectivity=db_connectivity,
        query_success=query_success
    ).json(by_alias=True)

    return HTMLResponse(content=response_body, status_code=200)
    
    




