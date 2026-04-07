"""LLM client — Uses Claude Code CLI as primary engine (no API key needed).

Falls back to API providers for hackathon (GLM-4, Kimi, etc.) if configured.
"""

import os
import json
import asyncio
import subprocess
import httpx
from loguru import logger


class LLMClient:
    """LLM client — Claude Code CLI first, API fallback."""

    def __init__(self, provider: str = "claude_code"):
        self.provider = provider
        self.client = httpx.AsyncClient(timeout=60) if provider != "claude_code" else None
        self.claude_path = self._find_claude()

    def _find_claude(self) -> str:
        """Find claude CLI binary."""
        for path in ["/Users/HUGOMORICEAU/.local/bin/claude", "claude"]:
            try:
                result = subprocess.run([path, "--version"], capture_output=True, timeout=5)
                if result.returncode == 0:
                    logger.info(f"Claude Code CLI found: {path}")
                    return path
            except (FileNotFoundError, subprocess.TimeoutExpired):
                continue
        logger.warning("Claude Code CLI not found, will use fallback")
        return ""

    async def chat(self, prompt: str, system: str = "", temperature: float = 0.7) -> str:
        """Send prompt to LLM. Claude Code CLI is the default (free via existing subscription)."""
        # Primary: Claude Code CLI
        if self.provider == "claude_code" and self.claude_path:
            return await self._claude_code(prompt, system)

        # Fallbacks for hackathon
        try:
            if self.provider == "zhipu":
                return await self._zhipu(prompt, system, temperature)
            elif self.provider == "kimi":
                return await self._kimi(prompt, system, temperature)
            elif self.provider == "openai":
                return await self._openai(prompt, system, temperature)
            elif self.provider == "anthropic":
                return await self._anthropic(prompt, system, temperature)
            else:
                # Default to Claude Code
                if self.claude_path:
                    return await self._claude_code(prompt, system)
                return json.dumps({"error": "No LLM configured"})
        except Exception as e:
            logger.error(f"LLM error ({self.provider}): {e}")
            # Try Claude Code as ultimate fallback
            if self.claude_path:
                return await self._claude_code(prompt, system)
            return json.dumps({"error": str(e), "fallback": True})

    async def _claude_code(self, prompt: str, system: str = "") -> str:
        """Use Claude Code CLI — same model, no extra API cost."""
        full_prompt = prompt
        if system:
            full_prompt = f"{system}\n\n{prompt}"

        try:
            proc = await asyncio.create_subprocess_exec(
                self.claude_path, "-p", full_prompt,
                "--output-format", "text",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=120)

            if proc.returncode == 0:
                response = stdout.decode().strip()
                logger.debug(f"Claude Code response: {response[:100]}...")
                return response
            else:
                error = stderr.decode().strip()
                logger.error(f"Claude Code CLI error: {error[:200]}")
                return json.dumps({"error": error[:200]})

        except asyncio.TimeoutError:
            logger.error("Claude Code CLI timeout (120s)")
            return json.dumps({"error": "Claude Code timeout"})
        except Exception as e:
            logger.error(f"Claude Code CLI exception: {e}")
            return json.dumps({"error": str(e)})

    async def _zhipu(self, prompt: str, system: str, temperature: float) -> str:
        """Zhipu GLM-4 API (hackathon)."""
        api_key = os.getenv("ZHIPU_API_KEY", "")
        if not api_key:
            return await self._claude_code(prompt, system)
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        resp = await self.client.post(
            "https://open.bigmodel.cn/api/paas/v4/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": "glm-4", "messages": messages, "temperature": temperature}
        )
        return resp.json()["choices"][0]["message"]["content"]

    async def _kimi(self, prompt: str, system: str, temperature: float) -> str:
        """Moonshot Kimi API (hackathon)."""
        api_key = os.getenv("KIMI_API_KEY", "")
        if not api_key:
            return await self._claude_code(prompt, system)
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        resp = await self.client.post(
            "https://api.moonshot.cn/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": "moonshot-v1-8k", "messages": messages, "temperature": temperature}
        )
        return resp.json()["choices"][0]["message"]["content"]

    async def _openai(self, prompt: str, system: str, temperature: float) -> str:
        """OpenAI API fallback."""
        api_key = os.getenv("OPENAI_API_KEY", "")
        if not api_key:
            return await self._claude_code(prompt, system)
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        resp = await self.client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": "gpt-4o-mini", "messages": messages, "temperature": temperature}
        )
        return resp.json()["choices"][0]["message"]["content"]

    async def _anthropic(self, prompt: str, system: str, temperature: float) -> str:
        """Anthropic API fallback."""
        api_key = os.getenv("ANTHROPIC_API_KEY", "")
        if not api_key:
            return await self._claude_code(prompt, system)
        resp = await self.client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": "claude-sonnet-4-6",
                "max_tokens": 4096,
                "system": system or "You are a helpful AI agent.",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature,
            }
        )
        return resp.json()["content"][0]["text"]

    async def close(self):
        if self.client:
            await self.client.aclose()
