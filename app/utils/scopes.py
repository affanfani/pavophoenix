

API_SCOPES = [
    "post:agency",
    "post:application",
    "get:quotes",
    "select:quote"
]

EMBED_SCOPES = [
    "access:embed",
]

INTERNAL_SCOPES = [
    "use:internal",
    "check:heartbeat",
]

def get_scopes():
    return API_SCOPES

def get_embed_scopes():
    return EMBED_SCOPES 

def get_internal_scopes():
    return INTERNAL_SCOPES

def has_scope(scope, allowed_scopes=API_SCOPES):
    return scope in allowed_scopes

def has_embed_scope(scope, embed_scopes=EMBED_SCOPES):
    return scope in embed_scopes

def has_internal_scope(scope, internal_scopes=INTERNAL_SCOPES):
    return scope in internal_scopes

def has_mixed_scopes(scopes):
    
    input_scopes = set(scopes.split())
    
    # Check which categories the scopes belong to
    categories = {
        "available": input_scopes.intersection(API_SCOPES),
        "embed": input_scopes.intersection(EMBED_SCOPES),
        "internal": input_scopes.intersection(INTERNAL_SCOPES)
    }

    # Count how many categories have been used
    used_categories = sum(bool(scopes) for scopes in categories.values())
    
    # Return True if more than one category is used, False otherwise
    return used_categories > 1

