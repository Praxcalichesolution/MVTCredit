"""
ai/client.py - AIClient singleton for MVT Credit System.
Supports Claude, OpenAI, and local OpenAI-compatible endpoints.
"""
import json
import logging
import os
from typing import AsyncGenerator

log = logging.getLogger("mvt_credit.ai")

SUPPORTED_PROVIDERS = ("claude", "openai", "local")


def _env_provider() -> str:
    provider = os.getenv("AI_PROVIDER", "claude").lower().strip()
    return provider if provider in SUPPORTED_PROVIDERS else "claude"


class AIClient:
    def __init__(self):
        self.provider: str = _env_provider()

    def set_provider(self, provider: str):
        provider = (provider or "claude").lower().strip()
        self.provider = provider if provider in SUPPORTED_PROVIDERS else "claude"

    def _load_provider_from_db(self) -> str:
        try:
            from database.db import SessionLocal
            from database.models import AppConfig

            db = SessionLocal()
            try:
                row = db.get(AppConfig, "ai_provider")
                if row and row.value:
                    provider = row.value.lower().strip()
                    if provider in SUPPORTED_PROVIDERS:
                        return provider
            finally:
                db.close()
        except Exception:
            pass
        return self.provider

    def _get_connector_config(self, provider: str) -> dict:
        defaults = {
            "claude": {
                "model": os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6"),
                "api_key": os.getenv("ANTHROPIC_API_KEY", ""),
                "url": "",
            },
            "openai": {
                "model": os.getenv("OPENAI_MODEL", "gpt-4.1"),
                "api_key": os.getenv("OPENAI_API_KEY", ""),
                "url": os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
            },
            "local": {
                "model": os.getenv("LOCAL_LLM_MODEL", "llama-3.1-8b-instruct"),
                "api_key": os.getenv("LOCAL_LLM_API_KEY", ""),
                "url": os.getenv("LOCAL_LLM_URL", "http://localhost:1234/v1"),
            },
        }
        config = dict(defaults.get(provider, defaults["claude"]))
        config["provider"] = provider

        try:
            from database.db import SessionLocal, get_active_ai_connector

            db = SessionLocal()
            try:
                row = get_active_ai_connector(db, provider=provider)
                if row:
                    extra = {}
                    try:
                        extra = json.loads(row[4] or "{}")
                    except Exception:
                        extra = {}
                    config["url"] = (row[2] or config.get("url") or "").rstrip("/")
                    config["api_key"] = row[3] or config.get("api_key", "")
                    config["model"] = extra.get("model", config.get("model", ""))
                    config["temperature"] = extra.get("temperature", 0.3)
                    config["max_tokens"] = extra.get("max_tokens", 1024)
            finally:
                db.close()
        except Exception:
            pass

        return config

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        stream: bool = True,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncGenerator[str, None]:
        provider = self._load_provider_from_db()
        cfg = self._get_connector_config(provider)
        model = model or cfg.get("model")
        temperature = temperature if temperature is not None else cfg.get("temperature", 0.3)
        max_tokens = max_tokens if max_tokens is not None else cfg.get("max_tokens", 1024)

        if provider == "local":
            from ai.local_adapter import generate_local

            async for chunk in generate_local(
                system_prompt,
                user_prompt,
                stream,
                base_url=cfg.get("url"),
                model=model,
                api_key=cfg.get("api_key"),
                temperature=temperature,
                max_tokens=max_tokens,
            ):
                yield chunk
            return

        if provider == "openai":
            from ai.openai_adapter import generate_openai

            async for chunk in generate_openai(
                system_prompt,
                user_prompt,
                stream=stream,
                base_url=cfg.get("url"),
                model=model,
                api_key=cfg.get("api_key"),
                temperature=temperature,
                max_tokens=max_tokens,
            ):
                yield chunk
            return

        from ai.claude_adapter import generate_claude

        async for chunk in generate_claude(
            system_prompt,
            user_prompt,
            stream=stream,
            model=model,
            api_key=cfg.get("api_key"),
            temperature=temperature,
            max_tokens=max_tokens,
        ):
            yield chunk

    async def generate_full(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        parts = []
        async for chunk in self.generate(
            system_prompt,
            user_prompt,
            stream=False,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        ):
            parts.append(chunk)
        return "".join(parts)

    async def use_tool(self, system_prompt: str, user_prompt: str, tools: list) -> dict:
        provider = self._load_provider_from_db()
        cfg = self._get_connector_config(provider)

        if provider == "local":
            from ai.local_adapter import extract_with_tool_local

            return await extract_with_tool_local(
                system_prompt,
                user_prompt,
                tools,
                base_url=cfg.get("url"),
                model=cfg.get("model"),
                api_key=cfg.get("api_key"),
            )

        if provider == "openai":
            from ai.openai_adapter import extract_with_tool_openai

            return await extract_with_tool_openai(
                system_prompt,
                user_prompt,
                tools,
                base_url=cfg.get("url"),
                model=cfg.get("model"),
                api_key=cfg.get("api_key"),
            )

        from ai.claude_adapter import extract_with_tool_claude

        return await extract_with_tool_claude(
            system_prompt,
            user_prompt,
            tools,
            model=cfg.get("model"),
            api_key=cfg.get("api_key"),
        )

    def get_status(self) -> dict:
        provider = self._load_provider_from_db()
        cfg = self._get_connector_config(provider)
        return {
            "provider": provider,
            "model": cfg.get("model", ""),
            "endpoint": cfg.get("url", ""),
            "has_api_key": bool(cfg.get("api_key")),
            "data_egress": (
                "Zero - On-Premise only" if provider == "local"
                else "Cloud (encrypted)"
            ),
        }


ai_client = AIClient()
