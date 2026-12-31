"""Entrypoint for Mparanza's narrow hosted-service application."""

from __future__ import annotations

from modules.hosted_services.api import app, create_app

from modules.hosted_services.orbita import router as orbita_router
from modules.hosted_services.orbita_mcp import router as orbita_mcp_router
from modules.hosted_services.plugin_downloads import register_plugin_downloads

register_plugin_downloads(app)
app.include_router(orbita_router)
app.include_router(orbita_mcp_router)

__all__ = ["app", "create_app"]
