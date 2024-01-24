from app.utils import db


async def get_provider_short_name_by_provider_name(provider_name: str) -> str:
    """
    Get the provider short name from the provider name.
    """
    async with db.pool.connection() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute(
                "SELECT short_name FROM reference.providers WHERE provider_name = %s",
                (provider_name,),
            )
            provider = await cursor.fetchone()
    return provider.short_name
