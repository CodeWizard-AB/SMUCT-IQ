# api.py: the one place that talks to the FastAPI back end over HTTP.
# Pages never call httpx themselves. They call functions in auth_service.py.

import os

import httpx

from frontend.services import session

# Change it by setting an API_URL environment variable, or edit the text here.
BASE_URL = os.getenv("API_URL", "http://127.0.0.1:8001")


class ApiError(Exception):
    """Something went wrong. str(error) is a message that is safe to show the user."""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def error_text(response):
    """Pull a readable message out of an error answer from FastAPI."""
    try:
        detail = response.json().get("detail")
    except (ValueError, AttributeError):
        detail = None
    if isinstance(detail, str):
        return detail
    if isinstance(detail, list):  # validation errors: [{"loc": [...], "msg": "..."}]
        return ", ".join(f"{item['loc'][-1]}: {item['msg']}" for item in detail)
    return f"Server error ({response.status_code})."


async def _send(method, path, data=None, form=None, token=None, timeout=30, files=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        # 30 seconds by default because a free cloud database can be slow to wake up
        async with httpx.AsyncClient(base_url=BASE_URL, timeout=timeout) as client:
            return await client.request(method, path, json=data, data=form, files=files, headers=headers)
    except httpx.TimeoutException:
        raise ApiError("The server took too long to answer. Try again.")
    except httpx.HTTPError:
        raise ApiError(f"Can't reach the server at {BASE_URL}. Is the back end running?")


async def refresh_tokens():
    """Swap the refresh token for new tokens. Returns True if it worked."""
    if not session.refresh_token:
        return False
    response = await _send("POST", "/api/v1/auth/refresh", {"refresh_token": session.refresh_token})
    if response.is_error:
        return False
    body = response.json()
    session.access_token = body.get("access_token", session.access_token)
    session.refresh_token = body.get("refresh_token", session.refresh_token)
    return True


async def request(method, path, data=None, form=None, auth=False, timeout=30, files=None):
    """Send a request. Returns the JSON answer (a dict), or raises ApiError.
    auth=True adds the login token, and quietly refreshes it once if it expired.
    timeout is in seconds (slow jobs like AI generation pass a bigger number).
    files is for uploads: [("files", (name, bytes, mime_type))]. Put the other fields in form."""
    token = session.access_token if auth else None
    response = await _send(method, path, data, form, token, timeout, files)

    if response.status_code == 401 and auth and await refresh_tokens():
        response = await _send(method, path, data, form, session.access_token, timeout, files)

    if response.is_error:
        raise ApiError(error_text(response), response.status_code)
    try:
        return response.json()
    except ValueError:  # an empty answer is fine, for example after logout
        return {}


async def request_text(method, path, auth=False, timeout=30):
    """Send an API request and return its successful response body as text."""
    token = session.access_token if auth else None
    response = await _send(method, path, token=token, timeout=timeout)

    if response.status_code == 401 and auth and await refresh_tokens():
        response = await _send(method, path, token=session.access_token, timeout=timeout)

    if response.is_error:
        raise ApiError(error_text(response), response.status_code)
    return response.text