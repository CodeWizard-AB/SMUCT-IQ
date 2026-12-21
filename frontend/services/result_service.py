"""Student result and performance API calls."""

from frontend.services.api import request

PREFIX = "/api/v1/student"
PAGE_SIZE = 100


async def list_results():
    return await _list(f"{PREFIX}/results")


async def performance():
    return await request("GET", f"{PREFIX}/performance", auth=True)


async def performance_history():
    return await _list(f"{PREFIX}/performance/history")


async def performance_topics():
    return await _list(f"{PREFIX}/performance/topics")


async def _list(path):
    items, page = [], 1
    while True:
        body = await request(
            "GET",
            f"{path}?page={page}&page_size={PAGE_SIZE}",
            auth=True,
        )
        batch = body["items"] if isinstance(body, dict) else body
        items.extend(batch)
        total = body.get("total") if isinstance(body, dict) else None
        if (
            len(batch) < PAGE_SIZE
            or (total is not None and len(items) >= total)
            or page >= 50
        ):
            return items
        page += 1
