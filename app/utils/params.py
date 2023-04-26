# TODO PSEUDOCODE, will not work yet until you code it :)
async def get_parameters(prefix: str, params: list, parameter_store=None) -> dict:
    fields = [f"{prefix}/{field}" for field in params]
    return {
        field: parameter_store[field] for field in fields if field in parameter_store
    }
