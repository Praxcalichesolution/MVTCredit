"""
ai/claude_adapter.py - Anthropic Claude adapter for MVT Credit System.
Handles streaming and non-streaming generation, plus tool-use extraction.
Gracefully degrades to a local fallback if no API key is configured.
"""
import warnings
import logging
import os

try:
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except Exception:
    pass

import ssl
try:
    ssl._create_default_https_context = ssl._create_unverified_context
except Exception:
    pass

from typing import AsyncGenerator, Optional

try:
    import httpx
    import anthropic
    from dotenv import load_dotenv
    load_dotenv()
    _ANTHROPIC_AVAILABLE = True
except ImportError:
    _ANTHROPIC_AVAILABLE = False

log = logging.getLogger("mvt_credit.ai")

MODEL = "claude-sonnet-4-6"


def _get_client(api_key: Optional[str] = None):
    if not _ANTHROPIC_AVAILABLE:
        return None
    api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
    if not api_key or api_key.startswith("sk-placeholder") or api_key in ("your_key_here", ""):
        return None
    try:
        http_client = httpx.Client(verify=False, trust_env=False, timeout=60.0)
        return anthropic.Anthropic(api_key=api_key, http_client=http_client)
    except Exception as exc:
        log.warning("Claude client init failed: %s", exc)
        return None


async def generate_claude(
    system_prompt: str,
    user_prompt: str,
    stream: bool = True,
    model: Optional[str] = None,
    api_key: Optional[str] = None,
    temperature: float = 0.2,
    max_tokens: int = 1500,
) -> AsyncGenerator[str, None]:
    """Stream (or return) a Claude response. Yields text chunks."""
    client = _get_client(api_key=api_key)
    if not client:
        yield (
            "[MVT Credit] AI provider is not configured. "
            "Set ANTHROPIC_API_KEY in your .env file to enable live AI responses."
        )
        return

    try:
        try:
            with client.messages.stream(
                model=model or MODEL,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            ) as s:
                for text in s.text_stream:
                    yield text
        except AttributeError:
            # Fallback for older anthropic SDK versions
            response = client.messages.create(
                model=model or MODEL,
                max_tokens=max_tokens,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
                stream=True,
                temperature=temperature,
            )
            for event in response:
                if hasattr(event, "delta") and hasattr(event.delta, "text"):
                    yield event.delta.text
                elif hasattr(event, "type") and event.type == "content_block_delta":
                    yield getattr(event.delta, "text", "")

    except Exception as exc:
        error_msg = str(exc)
        log.error("Claude generation error: %s", error_msg)
        if "api_key" in error_msg.lower() or "auth" in error_msg.lower():
            yield "[Authentication error - check ANTHROPIC_API_KEY in .env]"
        elif "model" in error_msg.lower():
            yield f"[Model error: {error_msg[:100]}]"
        else:
            yield f"[Claude error: {error_msg[:150]}]"


async def extract_with_tool_claude(
    system_prompt: str,
    user_prompt: str,
    tools: list,
    model: Optional[str] = None,
    api_key: Optional[str] = None,
) -> dict:
    """Use Claude tool-use for structured parameter extraction."""
    client = _get_client(api_key=api_key)
    if not client:
        return {"success": False, "error": "No API key or anthropic not installed"}

    try:
        response = client.messages.create(
            model=model or MODEL,
            max_tokens=1024,
            system=system_prompt,
            tools=tools,
            messages=[{"role": "user", "content": user_prompt}],
        )
        for block in response.content:
            if block.type == "tool_use":
                return {
                    "tool_name": block.name,
                    "parameters": block.input,
                    "success": True,
                }
        raw = response.content[0].text if response.content else ""
        return {"success": False, "raw": raw}

    except Exception as exc:
        log.error("Claude tool-use error: %s", exc)
        return {"success": False, "error": str(exc)}
