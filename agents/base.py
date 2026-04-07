"""Base agent class for all MoneyBot agents."""

import json
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any
from loguru import logger

from config.database import get_db


@dataclass
class AgentMessage:
    """Message passed between agents."""
    sender: str
    receiver: str
    action: str
    payload: dict = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


@dataclass
class AgentResult:
    """Result from an agent action."""
    success: bool
    data: Any = None
    error: str | None = None
    next_action: str | None = None


class BaseAgent(ABC):
    """Base class for all MoneyBot agents."""

    name: str = "base"
    description: str = "Base agent"

    def __init__(self, llm_client=None):
        self.llm = llm_client
        self.logger = logger.bind(agent=self.name)

    @abstractmethod
    async def execute(self, task: dict, user_id: int) -> AgentResult:
        """Execute a task. Must be implemented by subclasses."""
        ...

    async def think(self, prompt: str, context: str = "") -> str:
        """Use LLM to reason about a task."""
        if self.llm is None:
            return f"[LLM not configured] Would process: {prompt[:100]}"

        full_prompt = f"""You are {self.name}, a specialized agent in MoneyBot.
Your role: {self.description}

Context: {context}

Task: {prompt}

Respond with a JSON object containing your analysis and recommended actions."""

        response = await self.llm.chat(full_prompt)
        return response

    def log_task(self, user_id: int, action: str, input_data: dict,
                 output_data: Any = None, status: str = "pending", error: str = None):
        """Log a task to the database."""
        db = get_db()
        db.execute(
            """INSERT INTO agent_tasks (user_id, agent_type, action, input_data, output_data, status, error)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (user_id, self.name, action, json.dumps(input_data),
             json.dumps(output_data) if output_data else None, status, error)
        )
        db.commit()
        db.close()

    def save_memory(self, user_id: int, key: str, value: str, category: str = "general"):
        """Save to agent memory."""
        db = get_db()
        db.execute(
            "INSERT OR REPLACE INTO memory (user_id, key, value, category) VALUES (?, ?, ?, ?)",
            (user_id, key, value, category)
        )
        db.commit()
        db.close()

    def recall(self, user_id: int, key: str) -> str | None:
        """Recall from agent memory."""
        db = get_db()
        row = db.execute(
            "SELECT value FROM memory WHERE user_id = ? AND key = ? ORDER BY created_at DESC LIMIT 1",
            (user_id, key)
        ).fetchone()
        db.close()
        return row["value"] if row else None
