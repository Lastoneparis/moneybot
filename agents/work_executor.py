"""WorkExecutor — Actually does the freelance work.

When a contract is found, this agent:
1. Understands the requirements
2. Does the work using Claude Code + terminal + browser
3. Saves deliverables
4. Sends completed work to client via email
"""

import asyncio
import subprocess
import json
from datetime import datetime
from pathlib import Path
from loguru import logger

OUTPUT_DIR = Path(__file__).parent.parent / "output"
WORK_DIR = OUTPUT_DIR / "deliverables"
WORK_DIR.mkdir(parents=True, exist_ok=True)

CLAUDE_PATH = "/Users/HUGOMORICEAU/.local/bin/claude"


class WorkExecutor:
    """Does the actual freelance work."""

    def __init__(self, llm):
        self.llm = llm

    async def execute_job(self, job_title: str, job_description: str,
                          job_type: str = "auto") -> dict:
        """Execute a freelance job and produce deliverables."""
        logger.info(f"Executing job: {job_title[:50]}")

        # Determine job type if not specified
        if job_type == "auto":
            job_type = self._classify_job(job_title, job_description)

        handlers = {
            "python_script": self._do_python_script,
            "web_scraper": self._do_web_scraper,
            "api_integration": self._do_api_integration,
            "data_analysis": self._do_data_analysis,
            "content_writing": self._do_content_writing,
            "automation": self._do_automation_script,
            "chatbot": self._do_chatbot,
            "general": self._do_general,
        }

        handler = handlers.get(job_type, self._do_general)
        result = await handler(job_title, job_description)

        # Save delivery record
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        record_file = WORK_DIR / f"job_{ts}.json"
        with open(record_file, "w") as f:
            json.dump({
                "title": job_title,
                "description": job_description[:500],
                "type": job_type,
                "deliverables": result.get("files", []),
                "completed_at": datetime.now().isoformat(),
            }, f, indent=2)

        return result

    def _classify_job(self, title: str, desc: str) -> str:
        """Classify what type of work this is."""
        text = (title + " " + desc).lower()
        if any(w in text for w in ["scrape", "scraping", "crawl", "extract data"]):
            return "web_scraper"
        if any(w in text for w in ["api", "integration", "endpoint", "rest", "webhook"]):
            return "api_integration"
        if any(w in text for w in ["data", "analysis", "csv", "excel", "pandas", "report"]):
            return "data_analysis"
        if any(w in text for w in ["article", "blog", "content", "write", "copy", "seo"]):
            return "content_writing"
        if any(w in text for w in ["automat", "bot", "cron", "script", "workflow"]):
            return "automation"
        if any(w in text for w in ["chatbot", "chat bot", "conversational", "gpt"]):
            return "chatbot"
        if any(w in text for w in ["python", "script", "code", "program"]):
            return "python_script"
        return "general"

    async def _do_python_script(self, title: str, desc: str) -> dict:
        """Write a Python script as deliverable."""
        code = await self.llm.chat(
            f"Write a complete, production-ready Python script for this job:\n"
            f"Title: {title}\nDescription: {desc[:300]}\n\n"
            f"Include: docstring, error handling, argparse for CLI usage, "
            f"requirements comment at top. Make it ready to run.",
            fast=False,
        )

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = WORK_DIR / f"script_{ts}.py"
        with open(filepath, "w") as f:
            f.write(code)

        readme = WORK_DIR / f"README_{ts}.md"
        with open(readme, "w") as f:
            f.write(f"# Deliverable: {title}\n\n")
            f.write(f"## Description\n{desc[:500]}\n\n")
            f.write(f"## Files\n- `{filepath.name}` — Main script\n\n")
            f.write(f"## Usage\n```bash\npython {filepath.name}\n```\n")

        logger.info(f"Python script delivered: {filepath.name}")
        return {"files": [str(filepath), str(readme)], "type": "python_script"}

    async def _do_web_scraper(self, title: str, desc: str) -> dict:
        """Build a web scraper."""
        code = await self.llm.chat(
            f"Write a complete Python web scraper for:\n"
            f"Title: {title}\nDescription: {desc[:300]}\n\n"
            f"Use httpx + beautifulsoup4. Include: rate limiting, "
            f"error handling, CSV output, CLI args. Production ready.",
            fast=False,
        )

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = WORK_DIR / f"scraper_{ts}.py"
        with open(filepath, "w") as f:
            f.write(code)

        return {"files": [str(filepath)], "type": "web_scraper"}

    async def _do_api_integration(self, title: str, desc: str) -> dict:
        """Build an API integration."""
        code = await self.llm.chat(
            f"Write a complete Python API integration for:\n"
            f"Title: {title}\nDescription: {desc[:300]}\n\n"
            f"Use httpx. Include: auth handling, error handling, retry logic, "
            f"type hints, example usage. Production ready.",
            fast=False,
        )

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = WORK_DIR / f"api_integration_{ts}.py"
        with open(filepath, "w") as f:
            f.write(code)

        return {"files": [str(filepath)], "type": "api_integration"}

    async def _do_data_analysis(self, title: str, desc: str) -> dict:
        """Do data analysis work."""
        code = await self.llm.chat(
            f"Write a complete Python data analysis script for:\n"
            f"Title: {title}\nDescription: {desc[:300]}\n\n"
            f"Use pandas. Generate: summary stats, visualizations (matplotlib), "
            f"insights report in markdown. Production ready.",
            fast=False,
        )

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = WORK_DIR / f"analysis_{ts}.py"
        with open(filepath, "w") as f:
            f.write(code)

        return {"files": [str(filepath)], "type": "data_analysis"}

    async def _do_content_writing(self, title: str, desc: str) -> dict:
        """Write content (articles, copy, etc.)."""
        content = await self.llm.chat(
            f"Write professional content for this job:\n"
            f"Title: {title}\nDescription: {desc[:300]}\n\n"
            f"Write 800+ words. SEO optimized if relevant. "
            f"Professional tone. Include headings, structure.",
            fast=False,
        )

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = WORK_DIR / f"content_{ts}.md"
        with open(filepath, "w") as f:
            f.write(f"# {title}\n\n{content}\n")

        return {"files": [str(filepath)], "type": "content_writing"}

    async def _do_automation_script(self, title: str, desc: str) -> dict:
        """Build an automation script."""
        code = await self.llm.chat(
            f"Write a complete automation script for:\n"
            f"Title: {title}\nDescription: {desc[:300]}\n\n"
            f"Python. Include: scheduling support, logging, "
            f"error handling, config file, CLI args. Production ready.",
            fast=False,
        )

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = WORK_DIR / f"automation_{ts}.py"
        with open(filepath, "w") as f:
            f.write(code)

        return {"files": [str(filepath)], "type": "automation"}

    async def _do_chatbot(self, title: str, desc: str) -> dict:
        """Build a chatbot."""
        code = await self.llm.chat(
            f"Write a complete chatbot for:\n"
            f"Title: {title}\nDescription: {desc[:300]}\n\n"
            f"Python + httpx. Include: conversation memory, "
            f"multi-turn support, easy API swap. Production ready.",
            fast=False,
        )

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = WORK_DIR / f"chatbot_{ts}.py"
        with open(filepath, "w") as f:
            f.write(code)

        return {"files": [str(filepath)], "type": "chatbot"}

    async def _do_general(self, title: str, desc: str) -> dict:
        """Handle any general job."""
        result = await self.llm.chat(
            f"Complete this freelance job:\n"
            f"Title: {title}\nDescription: {desc[:300]}\n\n"
            f"Provide the complete deliverable. If it's code, write full code. "
            f"If it's content, write full content. Production quality.",
            fast=False,
        )

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        ext = ".py" if "```python" in result or "import " in result else ".md"
        filepath = WORK_DIR / f"deliverable_{ts}{ext}"
        with open(filepath, "w") as f:
            f.write(result)

        return {"files": [str(filepath)], "type": "general"}
