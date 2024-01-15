

AVAILABLE_SCOPES = [
    "post:agency",
    "post:application",
    "get:quotes",
    "select:quote"
]

def get_scopes():
    return AVAILABLE_SCOPES

def has_scope(scope, allowed_scopes=AVAILABLE_SCOPES):
    return scope in allowed_scopes
