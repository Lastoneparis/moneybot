"""Smart LLM Engine — Auto-fallback chain.

Priority: Claude Code CLI → Ollama (local) → Anthropic API → OpenAI → Built-in templates.
Auto-switches when rate limit, timeout, or error detected.
"""

import os
import json
import subprocess
import asyncio
import httpx
from pathlib import Path
from loguru import logger

CLAUDE_PATH = "/Users/HUGOMORICEAU/.local/bin/claude"


class LLMEngine:
    """Multi-provider LLM with automatic fallback."""

    def __init__(self, config: dict = None):
        self.config = config or {}
        self.primary = self.config.get("llm_provider", "claude_code")
        self.ollama_model = self.config.get("ollama_model", "llama3.1")
        self.ollama_url = self.config.get("ollama_url", "http://localhost:11434")
        self.anthropic_key = self.config.get("anthropic_api_key", "")
        self.openai_key = self.config.get("openai_api_key", "")

        self.client = httpx.AsyncClient(timeout=60)
        self.claude_failures = 0
        self.max_claude_failures = 3
        self._ollama_available = None
        self.last_provider = "none"
        self.call_count = 0
        self.provider_stats = {}

        logger.info(f"LLM Engine initialized. Primary: {self.primary}")

    async def chat(self, prompt: str, fast: bool = True) -> str:
        """Send prompt through the fallback chain until one succeeds.

        Auto-recovery: every 20 calls, retry Claude Code even if it failed before.
        This handles rate limit resets.
        """
        # Auto-recovery: periodically retry primary provider
        if self.claude_failures >= self.max_claude_failures and self.call_count % 20 == 0:
            logger.info("Auto-recovery: retrying Claude Code after cooldown...")
            self.claude_failures = 0  # Reset to give it another chance

        # Build provider chain based on config
        chain = self._build_chain(fast)

        for provider_name, provider_fn in chain:
            try:
                result = await provider_fn(prompt, fast)
                if result and not result.startswith("[") and len(result) > 10:
                    if provider_name == "claude_code":
                        self.claude_failures = 0
                    self.last_provider = provider_name
                    self.call_count += 1
                    self.provider_stats[provider_name] = self.provider_stats.get(provider_name, 0) + 1
                    # Save to DB for dashboard
                    self._save_llm_status(provider_name)
                    logger.debug(f"LLM success via {provider_name} ({len(result)} chars)")
                    return result
            except Exception as e:
                logger.warning(f"LLM {provider_name} failed: {e}")
                if provider_name == "claude_code":
                    self.claude_failures += 1
                continue

        # Ultimate fallback: template-based response
        return self._template_fallback(prompt)

    def _build_chain(self, fast: bool) -> list:
        """Build ordered provider chain."""
        chain = []

        # Primary provider first (unless too many failures)
        if self.primary == "claude_code" and self.claude_failures < self.max_claude_failures:
            chain.append(("claude_code", self._claude_code))
        elif self.primary == "ollama":
            chain.append(("ollama", self._ollama))
        elif self.primary == "anthropic":
            chain.append(("anthropic", self._anthropic))
        elif self.primary == "openai":
            chain.append(("openai", self._openai))

        # Fallbacks
        if ("ollama", self._ollama) not in chain:
            chain.append(("ollama", self._ollama))
        if ("claude_code", self._claude_code) not in chain and self.claude_failures < self.max_claude_failures:
            chain.append(("claude_code", self._claude_code))
        if self.anthropic_key and ("anthropic", self._anthropic) not in chain:
            chain.append(("anthropic", self._anthropic))
        if self.openai_key and ("openai", self._openai) not in chain:
            chain.append(("openai", self._openai))

        return chain

    async def _claude_code(self, prompt: str, fast: bool = True) -> str:
        """Claude Code CLI — free with existing subscription."""
        import subprocess
        model_flag = ["--model", "haiku"] if fast else []
        try:
            # Use sync subprocess in thread to avoid asyncio pipe issues
            result = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: subprocess.run(
                    [CLAUDE_PATH, "-p", prompt, "--output-format", "text"] + model_flag,
                    capture_output=True, text=True, timeout=60 if fast else 180
                )
            )
            if result.returncode == 0 and result.stdout.strip():
                self.last_provider = "claude_code"
                return result.stdout.strip()
            raise RuntimeError(result.stderr[:200] if result.stderr else "Empty response")
        except subprocess.TimeoutExpired:
            raise RuntimeError("Claude Code timeout")

    async def _ollama(self, prompt: str, fast: bool = True) -> str:
        """Ollama local model — free, offline, no rate limits."""
        if self._ollama_available is False:
            raise RuntimeError("Ollama not available")

        # Auto-detect model if configured one doesn't exist
        model = self.ollama_model
        try:
            tags_resp = await self.client.get(f"{self.ollama_url}/api/tags", timeout=5)
            if tags_resp.status_code == 200:
                available = [m["name"] for m in tags_resp.json().get("models", [])]
                if model not in available and available:
                    model = available[0]  # Use first available
                    logger.info(f"Ollama: using {model} (configured {self.ollama_model} not found)")
        except Exception:
            pass

        try:
            resp = await self.client.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"num_predict": 500 if fast else 2000},
                },
                timeout=60 if fast else 120,
            )
            if resp.status_code == 200:
                self._ollama_available = True
                return resp.json().get("response", "")
            else:
                self._ollama_available = False
                raise RuntimeError(f"Ollama HTTP {resp.status_code}")
        except httpx.ConnectError:
            self._ollama_available = False
            raise RuntimeError("Ollama not running")

    async def _anthropic(self, prompt: str, fast: bool = True) -> str:
        """Anthropic API — pay-per-use fallback."""
        resp = await self.client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": self.anthropic_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": "claude-haiku-4-5-20251001" if fast else "claude-sonnet-4-6",
                "max_tokens": 500 if fast else 2000,
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        data = resp.json()
        if "content" in data:
            return data["content"][0]["text"]
        raise RuntimeError(data.get("error", {}).get("message", "API error"))

    async def _openai(self, prompt: str, fast: bool = True) -> str:
        """OpenAI API fallback."""
        resp = await self.client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {self.openai_key}"},
            json={
                "model": "gpt-4o-mini" if fast else "gpt-4o",
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 500 if fast else 2000,
            },
        )
        data = resp.json()
        return data["choices"][0]["message"]["content"]

    def _template_fallback(self, prompt: str) -> str:
        """Zero-LLM fallback using templates."""
        prompt_lower = prompt.lower()
        if "proposal" in prompt_lower:
            return (
                "I'm an experienced developer with expertise in Python, automation, and AI. "
                "I've completed similar projects successfully and can deliver high-quality results "
                "within your timeline. I'd love to discuss the details and get started. "
                "Let's schedule a quick call to align on requirements."
            )
        elif "article" in prompt_lower or "content" in prompt_lower:
            return (
                "This is a rapidly evolving space with significant opportunities. "
                "The key trends to watch include AI automation, decentralized finance, "
                "and the creator economy. Tools that help professionals save time "
                "and increase productivity are seeing the highest adoption rates."
            )
        else:
            return f"Analysis of: {prompt[:100]}. Recommend further investigation."

    async def check_providers(self) -> dict:
        """Check which providers are available."""
        status = {}

        # Claude Code
        try:
            result = subprocess.run([CLAUDE_PATH, "--version"], capture_output=True, timeout=5)
            status["claude_code"] = result.returncode == 0
        except Exception:
            status["claude_code"] = False

        # Ollama
        try:
            resp = await self.client.get(f"{self.ollama_url}/api/tags", timeout=3)
            status["ollama"] = resp.status_code == 200
            if status["ollama"]:
                models = [m["name"] for m in resp.json().get("models", [])]
                status["ollama_models"] = models
        except Exception:
            status["ollama"] = False

        status["anthropic"] = bool(self.anthropic_key)
        status["openai"] = bool(self.openai_key)

        return status

    def _save_llm_status(self, provider: str):
        """Save LLM status for dashboard."""
        status_file = Path(__file__).parent.parent / "data" / "llm_status.json"
        try:
            with open(status_file, "w") as f:
                json.dump({
                    "current_provider": provider,
                    "primary": self.primary,
                    "call_count": self.call_count,
                    "provider_stats": self.provider_stats,
                    "claude_failures": self.claude_failures,
                    "ollama_available": self._ollama_available,
                }, f)
        except Exception:
            pass

    async def close(self):
        await self.client.aclose()
