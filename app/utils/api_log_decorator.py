import functools
import inspect
from typing import Callable, Any, Dict

from app.utils.api_logger import api_logger


def log_api_call(api_name: str):
    """
    Decorator for logging calls to external APIs (async version).

    This decorator handles async functions that make API calls.
    It extracts request details from function arguments regardless of naming.

    Args:
        api_name: Name of the API being called

    Returns:
        Callable: Decorator configured with the API name
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            # Extract request information from args/kwargs regardless of parameter names
            request_info = _extract_request_info(func, args, kwargs)

            # Start request logging
            log_uid = api_logger.start_request(
                api_name=api_name,
                endpoint=request_info.get("endpoint", ""),
                method=request_info.get("method", ""),
                request_data=request_info.get("body_data", None),
                headers=request_info.get("headers", None),
            )

            try:
                # Call the original function
                response = await func(*args, **kwargs)

                # Extract and log response information
                response_info = _extract_response_info(response)

                # Complete the log with response information
                api_logger.complete_request(
                    log_uid=log_uid,
                    status_code=response_info.get("status_code"),
                    response_data=response_info.get("response_data"),
                )

                return response
            except Exception as e:
                # Log the error
                api_logger.complete_request(
                    log_uid=log_uid, status_code=500, error=str(e)
                )
                # Re-raise the exception
                raise

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            # Extract request information from args/kwargs regardless of parameter names
            request_info = _extract_request_info(func, args, kwargs)

            # Start request logging
            log_uid = api_logger.start_request(
                api_name=api_name,
                endpoint=request_info.get("endpoint", ""),
                method=request_info.get("method", ""),
                request_data=request_info.get("body_data", None),
                headers=request_info.get("headers", None),
            )

            try:
                # Call the original function
                response = func(*args, **kwargs)

                # Extract and log response information
                response_info = _extract_response_info(response)

                # Complete the log with response information
                api_logger.complete_request(
                    log_uid=log_uid,
                    status_code=response_info.get("status_code"),
                    response_data=response_info.get("response_data"),
                )

                return response
            except Exception as e:
                # Log the error
                api_logger.complete_request(
                    log_uid=log_uid, status_code=500, error=str(e)
                )
                # Re-raise the exception
                raise

        # Return appropriate wrapper based on if the function is async or not
        if inspect.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


def _extract_request_info(func: Callable, args: tuple, kwargs: dict) -> Dict[str, Any]:
    """
    Extract request information from function arguments.

    Handles different parameter naming conventions by looking for common parameter names.

    Args:
        func: The original function
        args: Positional arguments
        kwargs: Keyword arguments

    Returns:
        Dict containing endpoint, method, body_data, and headers
    """
    # Get function signature
    sig = inspect.signature(func)
    bound_args = sig.bind(*args, **kwargs)
    bound_args.apply_defaults()
    params = bound_args.arguments

    # Extract endpoint (url or endpoint)
    endpoint = ""
    for key in ["url", "endpoint"]:
        if key in params:
            endpoint = params[key]
            break

    # Extract method (method, http_method)
    method = ""
    for key in ["method", "http_method"]:
        if key in params:
            method = params[key]
            break

    # Extract body data (data, body, body_data, json)
    body_data = None
    for key in ["data", "body", "body_data", "json"]:
        if key in params:
            body_data = params[key]
            break

    # Extract headers
    headers = None
    if "headers" in params:
        headers = params["headers"]

    return {
        "endpoint": endpoint,
        "method": method,
        "body_data": body_data,
        "headers": headers,
    }


def _extract_response_info(response: Any) -> Dict[str, Any]:
    """
    Extract status code and data from response object.

    Handles different response object structures.

    Args:
        response: The API response object

    Returns:
        Dict containing status_code and response_data
    """
    status_code = None
    response_data = None

    # If response is None, return early
    if response is None:
        return {"status_code": None, "response_data": None}

    # Extract status code
    if hasattr(response, "status_code"):
        status_code = response.status_code
    elif hasattr(response, "status"):
        status_code = response.status
    elif isinstance(response, dict) and "status_code" in response:
        status_code = response["status_code"]
    elif isinstance(response, dict) and "status" in response:
        status_code = response["status"]

    # Extract response data
    if hasattr(response, "json"):
        try:
            response_data = response.json()
        except Exception:
            if hasattr(response, "text"):
                response_data = response.text
            elif hasattr(response, "content") and response.content:
                try:
                    response_data = response.content.decode("utf-8")
                except Exception:
                    response_data = str(response.content)
    elif hasattr(response, "text"):
        response_data = response.text
    elif isinstance(response, dict):
        response_data = response
    else:
        response_data = str(response)

    return {"status_code": status_code, "response_data": response_data}
