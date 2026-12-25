from fastapi.staticfiles import StaticFiles
from starlette.responses import Response

HASHED_FILES = "_next/static/"


class WebFiles(StaticFiles):
    """The web interface. Browsers check for a newer version, except for files whose name changes with it."""

    async def get_response(self, path: str, scope) -> Response:
        response = await super().get_response(path, scope)
        hashed = path.startswith(HASHED_FILES) and response.status_code != 404
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if hashed else "no-cache"
        return response
