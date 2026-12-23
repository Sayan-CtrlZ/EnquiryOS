"""Vercel Python Serverless ASGI entrypoint exposing the EnquiryOS FastAPI app."""

from apps.api.main import app

__all__ = ["app"]
