"""Limit/offset pagination (audit D7).

The response body stays a plain list so existing clients keep working; the total count goes
in the `X-Total-Count` header (exposed to the browser via CORS)."""
from fastapi import Query, Response

DEFAULT_LIMIT = 50
MAX_LIMIT = 100


class Page:
    def __init__(self, limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT), offset: int = Query(0, ge=0)):
        self.limit, self.offset = limit, offset

    def slice(self, items: list, response: Response) -> list:
        response.headers["X-Total-Count"] = str(len(items))
        return items[self.offset:self.offset + self.limit]

    def apply(self, stmt, total: int, response: Response):
        response.headers["X-Total-Count"] = str(total)
        return stmt.limit(self.limit).offset(self.offset)
