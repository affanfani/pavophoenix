

AVAILABLE_SCOPES = [
    "post:agency",
    "post:application",
    "get:quotes",
    "select:quote"
]

EMBED_SCOPES = [
    "access:embed",
]

def get_scopes():
    return AVAILABLE_SCOPES

def get_embed_scopes():
    return EMBED_SCOPES 

def has_scope(scope, allowed_scopes=AVAILABLE_SCOPES):
    return scope in allowed_scopes

def has_embed_scope(scope, embed_scopes=EMBED_SCOPES):
    return scope in embed_scopes

