from datetime import datetime, timedelta
import pytz
from psycopg.rows import dict_row

from ...exceptions.exceptions import BadRequestException, InternalException
from app.utils import db

class AuthorizationToken:
    
    async def get_token_by_client(partner_uid):
        try:
            print(datetime.now(pytz.utc))
            dbUtil = await db.DatabaseUtil.create()
            async with dbUtil.pool.connection() as connection:
                async with connection.cursor(row_factory=dict_row) as cursor:
                    await cursor.execute(
                        """
                        SELECT token, refresh_token, allowed_scopes FROM authorization_tokens 
                        WHERE partner_uid = %s
                        ORDER BY expires_at DESC
                        """
                        , (partner_uid,)
                    )
                        
                    return await cursor.fetchone()
        except Exception as e:
            raise InternalException()
        
    async def get_token(token):
        try:
            dbUtil = await db.DatabaseUtil.create()
            async with dbUtil.pool.connection() as connection:
                async with connection.cursor(row_factory=dict_row) as cursor:
                    await cursor.execute(
                        """
                        SELECT token, expires_at FROM authorization_tokens 
                        WHERE token = %s
                        """
                        , (token, )
                    )
                        
                    return await cursor.fetchone()
        except Exception as e:
            raise InternalException()
    
    async def save_token(partner_uid, token, allowed_scopes, refresh_token):
        try:
            expires_at = datetime.now(pytz.utc) + timedelta(seconds=3600)
            
            dbUtil = await db.DatabaseUtil.create()
            async with dbUtil.pool.connection() as connection:
                async with connection.cursor() as cursor:
                    await cursor.execute(
                        """
                        INSERT INTO authorization_tokens 
                        (partner_uid, token, allowed_scopes, expires_at, refresh_token) 
                        VALUES (%s, %s, %s, %s, %s)
                        """
                        , (partner_uid, token, allowed_scopes, expires_at, refresh_token,)
                    )
                        
                    await connection.commit()
        except Exception as e:
            raise InternalException()
        
    async def expire_tokens(partner_uid, new_token):
        try:
            expires_at = datetime.now(pytz.utc)
            
            dbUtil = await db.DatabaseUtil.create()
            async with dbUtil.pool.connection() as connection:
                async with connection.cursor() as cursor:
                    await cursor.execute(
                        """
                        UPDATE authorization_tokens 
                        SET expires_at = %s 
                        WHERE partner_uid = %s AND token != %s AND expires_at > %s
                        """
                        , (expires_at, partner_uid, new_token, expires_at,)
                    )
                        
                    await connection.commit()
        except Exception as e:
            raise InternalException()
        
    