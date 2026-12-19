# auth_service.py: one function per Authentication endpoint (login only for now).

from frontend.services import session
from frontend.services.api import ApiError, request

PREFIX = "/api/v1/auth"

# Today /register only accepts full_name, email and password. When the back end gets
# a "role" field, set this to True and the role picked on the page will be sent too.
SEND_ROLE = False


async def register(name, email, password, role):
    # POST /register  ->  {"message": "..."}
    data = {"full_name": name, "email": email, "password": password}
    if SEND_ROLE:
        data["role"] = role  # "student" or "teacher"
    await request("POST", f"{PREFIX}/register", data)


async def login(email, password):
    # POST /login  ->  {"access_token": "...", "refresh_token": "...", ...}
    body = await request("POST", f"{PREFIX}/login", {"email": email, "password": password})
    if "access_token" not in body:
        raise ApiError("The server did not send a login token.")
    session.access_token = body["access_token"]
    session.refresh_token = body.get("refresh_token")
