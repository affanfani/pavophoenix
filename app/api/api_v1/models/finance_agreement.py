from app.utils import db
from psycopg.rows import dict_row

class FinanceAgreement:

    async def get_agreement(document_id):
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    SELECT agreement_id, quote_uid, document_id, status
                    FROM finance_agreements
                    WHERE document_id = %s
                    LIMIT 1
                    """
                    , (document_id,)
                )
                record = await cursor.fetchone()
                return record
    
    async def get_agreement_by_applicationid(application_uid):
        try:
            dbUtil = await db.DatabaseUtil.create()
            async with dbUtil.pool.connection() as connection:
                async with connection.cursor(row_factory=dict_row) as cursor:
                    await cursor.execute(
                        """
                        SELECT fa.agreement_id, fa.document_id, fa.status
                        FROM finance_agreements as fa
                        INNER JOIN funnel.quote as quo
                            ON fa.quote_uid = quo.quote_uid
                        WHERE quo.application_uid = %s
                        and fa.status != 'voided'
                        LIMIT 1
                        """
                        , (application_uid,)
                    )
                    record = await cursor.fetchone()
                    return record
        except Exception as e:
            print(f"An error occurred: {e}")
    
    async def get_agreement_by_quoteid(quote_uid):
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    SELECT agreement_id, document_id, status
                    FROM finance_agreements
                    WHERE quote_uid = %s
                    LIMIT 1
                    """
                    , (quote_uid,)
                )
                record = await cursor.fetchone()
                return record

    async def add_agreement(application_uid, quote_uid, document_id, insured_email, broker_email, platform='signNow'):
        try:
            dbUtil = await db.DatabaseUtil.create()
            async with dbUtil.pool.connection() as connection:
                async with connection.cursor(row_factory=dict_row) as cursor:
                    await cursor.execute(
                        """
                        INSERT INTO finance_agreements (quote_uid, application_uid, document_id, platform, insured_email, broker_email, status)
                        VALUES (%s, %s, %s, %s, %s, %s, 'created')
                        """
                        , (quote_uid, application_uid, document_id, platform, insured_email, broker_email,)
                    )
                    await connection.commit()
                    return True
        except Exception as e:
            print(f"An error occurred: {e}")
            return False
            
    async def update_status(agreement_id, status):
        try:
            dbUtil = await db.DatabaseUtil.create()
            async with dbUtil.pool.connection() as connection:
                async with connection.cursor(row_factory=dict_row) as cursor:
                    await cursor.execute(
                        """
                        UPDATE finance_agreements 
                        SET status = %s, updated_at = now()
                        WHERE agreement_id = %s
                        """
                        , (status, agreement_id,)
                    )
                    await connection.commit()
                    return True
        except Exception as e:
            print(f"An error occurred: {e}")
            return False
        

class FinanceAgreementEsignStatus:

    async def get_esign_status(document_id):
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    SELECT faes.status
                    FROM finance_agreement_esign_statuses as faes
                    INNER JOIN finance_agreements as fa
                        ON faes.agreement_id = fa.agreement_id
                    WHERE fa.document_id = %s
                    ORDER BY faes.created_at DESC
                    LIMIT 1
                    """
                    , (document_id,)
                )
                record = await cursor.fetchone()
                return record
            
    async def add_esign_status(agreement_id, email, event):
        try:
            dbUtil = await db.DatabaseUtil.create()
            async with dbUtil.pool.connection() as connection:
                async with connection.cursor(row_factory=dict_row) as cursor:
                    await cursor.execute(
                        """
                        INSERT INTO finance_agreement_esign_statuses (agreement_id, email, event)
                        VALUES (%s, %s, %s)
                        """
                        , (agreement_id, email, event,)
                    )
                    await connection.commit()
                    return True
        except Exception as e:
            print(f"An error occurred: {e}")
            return False