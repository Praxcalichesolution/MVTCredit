"""
ai/openai_adapter.py - OpenAI cloud adapter for MVT Credit System.
"""
import json
import os
from typing import AsyncGenerator, Optional

_DEFAULT_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
_DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1")


async def generate_openai(
    system_prompt: str,
    user_prompt: str,
    stream: bool = True,
    base_url: Optional[str] = None,
    model: Optional[str] = None,
    api_key: Optional[str] = None,
    temperature: float = 0.3,
    max_tokens: int = 1024,
) -> AsyncGenerator[str, None]:
    try:
      from openai import AsyncOpenAI
    except Exception:
      yield "[OpenAI SDK unavailable - install openai package.]"
      return

    key = api_key or os.getenv("OPENAI_API_KEY", "")
    if not key:
        yield "[OpenAI not configured - set OPENAI_API_KEY or add an OpenAI connector.]"
        return

    client = AsyncOpenAI(api_key=key, base_url=(base_url or _DEFAULT_URL).rstrip("/"))
    mdl = model or _DEFAULT_MODEL

    try:
        if stream:
            stream_resp = await client.chat.completions.create(
                model=mdl,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            )
            async for chunk in stream_resp:
                try:
                    delta = chunk.choices[0].delta.content or ""
                except Exception:
                    delta = ""
                if delta:
                    yield delta
        else:
            resp = await client.chat.completions.create(
                model=mdl,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
                stream=False,
            )
            text = resp.choices[0].message.content if resp.choices else ""
            if text:
                yield text
    except Exception as exc:
        yield f"[OpenAI error: {str(exc)[:150]}]"


async def extract_with_tool_openai(
    system_prompt: str,
    user_prompt: str,
    tools: list,
    base_url: Optional[str] = None,
    model: Optional[str] = None,
    api_key: Optional[str] = None,
) -> dict:
    try:
        from openai import AsyncOpenAI
    except Exception:
        return {"success": False, "error": "OpenAI SDK unavailable"}

    key = api_key or os.getenv("OPENAI_API_KEY", "")
    if not key:
        return {"success": False, "error": "OpenAI API key not configured"}

    client = AsyncOpenAI(api_key=key, base_url=(base_url or _DEFAULT_URL).rstrip("/"))
    mdl = model or _DEFAULT_MODEL
    function_tools = []
    for tool in tools:
        function_tools.append({
            "type": "function",
            "function": {
                "name": tool.get("name", "extract"),
                "description": tool.get("description", ""),
                "parameters": tool.get("input_schema", {"type": "object", "properties": {}}),
            },
        })

    try:
        resp = await client.chat.completions.create(
            model=mdl,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            tools=function_tools,
            tool_choice="auto",
            temperature=0,
        )
        choice = resp.choices[0] if resp.choices else None
        message = choice.message if choice else None
        if message and getattr(message, "tool_calls", None):
            tool_call = message.tool_calls[0]
            args = json.loads(tool_call.function.arguments or "{}")
            return {
                "success": True,
                "tool_name": tool_call.function.name,
                "parameters": args,
            }
        content = message.content if message else ""
        return {"success": False, "raw": content}
    except Exception as exc:
        return {"success": False, "error": str(exc)}
