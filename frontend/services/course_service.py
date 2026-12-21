# course_service.py: the Courses endpoints.
#   GET    /api/v1/courses              ->  {"items": [...], "total": N, "page": 1, "page_size": 20}
#   POST   /api/v1/courses              ->  creates a course for the logged-in teacher
#   GET    /api/v1/courses/{course_id}  ->  one course
#   PATCH  /api/v1/courses/{course_id}  ->  changes a course, answers with the course
#   DELETE /api/v1/courses/{course_id}  ->  removes it (204, no body)

from urllib.parse import urlencode

from frontend.services.api import request

PREFIX = "/api/v1/courses"
PAGE_SIZE = 100  # the most the server allows


async def list_courses(search="", is_active=None):
    """All of the teacher's courses (the server sends them in pages)."""
    items, page = [], 1
    while True:
        params = {"page": page, "page_size": PAGE_SIZE}
        if search.strip():
            params["search"] = search.strip()
        if is_active is not None:
            params["is_active"] = str(is_active).lower()
        body = await request(
            "GET",
            f"{PREFIX}?{urlencode(params)}",
            auth=True,
        )
        batch = body if isinstance(body, list) else (body.get("items") or [])
        items.extend(batch)
        total = body.get("total") if isinstance(body, dict) else None
        if (
            len(batch) < PAGE_SIZE
            or (total is not None and len(items) >= total)
            or page >= 50
        ):
            break
        page += 1
    return [normalize(raw) for raw in items]


async def get_course(course_id):
    return normalize(await request("GET", f"{PREFIX}/{course_id}", auth=True))


async def create_course(code, name, description="", level="", year=""):
    """Create a course. Raises ApiError (with a readable message) if the server says no."""
    body = await request("POST", PREFIX, data={
        "course_code": code, "name": name, "description": description,
        "educational_level": level, "academic_year": year, "is_active": True}, auth=True)
    return normalize(body)


async def update_course(course_id, code, name, description="", level="", year="", active=True):
    """Save changes to a course. Raises ApiError if the server says no."""
    body = await request("PATCH", f"{PREFIX}/{course_id}", data={
        "course_code": code, "name": name, "description": description,
        "educational_level": level, "academic_year": year, "is_active": active}, auth=True)
    return normalize(body)


async def delete_course(course_id):
    """Delete a course. There is no undo."""
    await request("DELETE", f"{PREFIX}/{course_id}", auth=True)


def normalize(raw):
    """Turn one course from the server into the shape the screen uses."""
    return {"id": raw.get("id"),
            "code": raw.get("course_code") or "",
            "name": raw.get("name") or "(no name)",
            "description": raw.get("description") or "",
            "level": raw.get("educational_level") or "",
            "year": raw.get("academic_year") or "",
            "active": raw.get("is_active", True)}