import bcrypt
import secrets
import base64

from ksuid import KsuidMs

def generate_uid(prefix):

    return f"{prefix}_{KsuidMs()}"

def generate_client_secret(length=16):
    
    secret_bytes = secrets.token_bytes(length)
    secret = base64.urlsafe_b64encode(secret_bytes).decode('utf-8')

    return secret

def hash_string(string):
    
    string = string.encode('utf-8')

    salt = bcrypt.gensalt()
    hashed_string = bcrypt.hashpw(string, salt)
    
    return hashed_string.decode('utf-8')

def verify_hashed_string(provided_string, hashed_string):
    
    provided_string = provided_string.encode('utf-8')

    # Ensuring the stored hash is also in bytes
    if isinstance(hashed_string, str):
        hashed_string = hashed_string.encode('utf-8')

    return bcrypt.checkpw(provided_string, hashed_string)

def generate_token(length=32):
    
    token_bytes = secrets.token_bytes(length)
    token = base64.urlsafe_b64encode(token_bytes).decode('utf-8')

    return token