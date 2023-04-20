from fastapi.testclient import TestClient
import logging
from unittest.mock import MagicMock

# TODO this is a bit of a WIP and needs to be connected to import our application. Additionally our app isn't yet fully configured for logging
# So this test is a bit redundant at the moment

# Import your FastAPI app instance
from app.main import app

client = TestClient(app)


def test_example_route():
    # Mock the logger's debug and error methods
    logger_mock = MagicMock(spec=logging.Logger)
    app.dependency_overrides[logging.Logger] = lambda: logger_mock

    response = client.get("/your_route")
    assert response.status_code == 200

    # Verify that the logger's debug method has been called with the expected messages
    logger_mock.debug.assert_any_call("Request: GET /your_route")
    logger_mock.debug.assert_any_call("Response: 200")

    # Verify that the logger's error method was not called
    logger_mock.error.assert_not_called()


def test_custom_exception():
    # Mock the logger's debug and error methods
    logger_mock = MagicMock(spec=logging.Logger)
    app.dependency_overrides[logging.Logger] = lambda: logger_mock

    response = client.get("/route_that_raises_custom_exception")
    assert response.status_code == 400
    assert response.json() == {"detail": "Custom Exception 1"}

    # Verify that the logger's debug method has been called with the expected messages
    logger_mock.debug.assert_any_call(
        "Request: GET /route_that_raises_custom_exception"
    )
    logger_mock.debug.assert_any_call("Response: 400")

    # Verify that the logger's error method was called with the expected message
    logger_mock.error.assert_called_once_with("Exception: Custom Exception 1")
