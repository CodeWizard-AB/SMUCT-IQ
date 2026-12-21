# result_service.py: the student's past results and performance numbers.
#   GET /api/v1/student/results            one row per finished attempt
#   GET /api/v1/student/performance        totals, recent exams, and a summary per course
#   GET /api/v1/student/performance/topics one row per topic

from frontend.services.api import request


def _items(body):  # lists arrive bare ([...]) or wrapped ({"items": [...], "total": 5})
    return body if isinstance(body, list) else (body.get("items") or [])


async def list_results():
    return _items(await request("GET", "/api/v1/student/results?page=1&page_size=100", auth=True))


async def performance():
    return await request("GET", "/api/v1/student/performance", auth=True)


async def performance_topics():
    return _items(await request("GET", "/api/v1/student/performance/topics?page=1&page_size=100", auth=True))
