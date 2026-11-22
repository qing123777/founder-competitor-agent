"""Production entry point: `uvicorn --factory pricing_agent.main:build`. Keep one long-running process,
so Hermes delegation stays non-blocking."""

from fastapi import FastAPI

from pricing_agent.app import create_app
from pricing_agent.settings import Settings


def build() -> FastAPI:
    return create_app(Settings.from_env())
