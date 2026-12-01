from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .app import create_admin_app


DIST = Path(__file__).resolve().parents[3] / "frontend" / "dist-admin"


def create_admin_web_app():
    app = create_admin_app()

    if not (DIST / "index.html").is_file():
        raise RuntimeError("Admin frontend build not found")

    if not (DIST / "assets").is_dir():
        raise RuntimeError("Admin assets not found")

    @app.get("/admin/", include_in_schema=False)
    def admin_page():
        return FileResponse(
            DIST / "index.html",
            headers={
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": (
                    "default-src 'self'; "
                    "script-src 'self'; "
                    "style-src 'self'; "
                    "connect-src 'self'; "
                    "frame-ancestors 'none'; "
                    "base-uri 'none'; "
                    "form-action 'self'"
                )
            }
        )

    app.mount(
        "/admin/assets",
        StaticFiles(directory=DIST / "assets"),
        name="admin-assets"
    )

    return app
