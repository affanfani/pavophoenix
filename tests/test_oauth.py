# tests/test_token.py

import pytest
from app.services.oauth.token import TokenService
from app.utils.exceptions import BadRequestException
from app.schemas.token import TokenRequestDTO, RefreshTokenRequestDTO

@pytest.mark.asyncio
async def test_token_creation(setup_database, client):
    print("Running test_token_creation")
    
    response = await client.post("/oauth/token/", json={
        "grant_type": "access_token",
        "client_id": "valid_client_id",
        "client_secret": "valid_client_secret",
        "scope": "api:*"
    })
    
    assert response.status_code == 200
    response_data = response.json()
    assert "accessToken" in response_data
    assert response_data["tokenType"] == "Bearer"