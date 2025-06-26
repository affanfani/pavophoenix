# tests/conftest.py

import sys
import os

# Add the project root directory to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient
from httpx import AsyncClient, ASGITransport
from app.db.base import Base 
from app.db.database import session_scope as real_session_scope
from main import app 

# Create an in-memory SQLite database URL
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
test_engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

# Override the dependency to use the in-memory database
def override_session_scope():
    def _session_scope():
        session = TestingSessionLocal()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            print(f"Error during database operation: {e}")
            raise
        finally:
            print("Closing session")
            session.close()

# Override the session_scope function in the app
app.dependency_overrides[real_session_scope] = override_session_scope()

@pytest.fixture(scope="module")
def setup_database():
    print("Creating test database schema")
    Base.metadata.create_all(bind=test_engine)
    yield
    print("Dropping test database schema")
    Base.metadata.drop_all(bind=test_engine)

@pytest.fixture
def client():
    transport = ASGITransport(app=app)
    client = AsyncClient(transport=transport, base_url="http://test/api/v1")
    yield client
    client.aclose() 
