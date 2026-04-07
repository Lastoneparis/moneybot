"""MoneyBot Memory — Persistent learning system.

The bot remembers:
- Which strategies worked (revenue generated)
- Which niches are profitable
- Which proposals got responses
- Which content types perform best
- Market conditions and patterns
- Lessons learned from failures

Memory auto-improves the bot over time.
"""

import json
import time
from pathlib import Path
from datetime import datetime
from loguru import logger

MEMORY_DIR = Path(__file__).parent.parent / "data" / "memory"
MEMORY_DIR.mkdir(parents=True, exist_ok=True)


class BotMemory:
    """Persistent memory for self-improvement."""

    def __init__(self):
        self.memory_file = MEMORY_DIR / "brain.json"
        self.learnings_file = MEMORY_DIR / "learnings.md"
        self.data = self._load()

    def _load(self) -> dict:
        if self.memory_file.exists():
            with open(self.memory_file) as f:
                return json.load(f)
        return {
            "strategies": {},         # strategy → {attempts, successes, revenue}
            "niches": {},             # niche → {content_count, revenue, best_platform}
            "content_performance": {}, # content_type → {count, total_revenue, avg_engagement}
            "platforms": {},          # platform → {posts, clicks, revenue}
            "skills_demand": {},      # skill → {gigs_found, proposals_sent, hired}
            "crypto_patterns": {},    # coin → {signals, correct_predictions}
            "defi_yields": [],        # historical yield opportunities
            "failures": [],           # what didn't work (learn from mistakes)
            "best_times": {},         # hour_of_day → {actions, revenue}
            "total_runtime_hours": 0,
            "total_cycles": 0,
            "version": 1,
        }

    def save(self):
        with open(self.memory_file, "w") as f:
            json.dump(self.data, f, indent=2)

    # ─── Learning Methods ─────────────────────────────────────────

    def learn_strategy(self, strategy: str, success: bool, revenue: float = 0):
        """Remember if a strategy worked."""
        if strategy not in self.data["strategies"]:
            self.data["strategies"][strategy] = {"attempts": 0, "successes": 0, "revenue": 0}
        s = self.data["strategies"][strategy]
        s["attempts"] += 1
        if success:
            s["successes"] += 1
        s["revenue"] += revenue
        self.save()

    def learn_niche(self, niche: str, content_type: str, revenue: float = 0):
        """Remember niche performance."""
        if niche not in self.data["niches"]:
            self.data["niches"][niche] = {"content_count": 0, "revenue": 0, "types": {}}
        n = self.data["niches"][niche]
        n["content_count"] += 1
        n["revenue"] += revenue
        n["types"][content_type] = n["types"].get(content_type, 0) + 1
        self.save()

    def learn_content(self, content_type: str, platform: str, revenue: float = 0):
        """Remember content type performance."""
        key = f"{content_type}_{platform}"
        if key not in self.data["content_performance"]:
            self.data["content_performance"][key] = {"count": 0, "revenue": 0}
        c = self.data["content_performance"][key]
        c["count"] += 1
        c["revenue"] += revenue
        self.save()

    def learn_skill_demand(self, skill: str, gigs_found: int = 0, proposal_sent: bool = False):
        """Track which skills have most demand."""
        if skill not in self.data["skills_demand"]:
            self.data["skills_demand"][skill] = {"gigs_found": 0, "proposals_sent": 0}
        s = self.data["skills_demand"][skill]
        s["gigs_found"] += gigs_found
        if proposal_sent:
            s["proposals_sent"] += 1
        self.save()

    def learn_failure(self, action: str, reason: str):
        """Remember failures to avoid repeating them."""
        self.data["failures"].append({
            "action": action,
            "reason": reason,
            "time": datetime.now().isoformat(),
        })
        # Keep last 50 failures
        self.data["failures"] = self.data["failures"][-50:]
        self.save()

    def learn_defi_yield(self, pool: str, chain: str, apy: float):
        """Track DeFi yield history."""
        self.data["defi_yields"].append({
            "pool": pool, "chain": chain, "apy": apy,
            "time": datetime.now().isoformat(),
        })
        self.data["defi_yields"] = self.data["defi_yields"][-100:]
        self.save()

    def update_runtime(self, cycles: int = 1, hours: float = 0):
        """Track total runtime."""
        self.data["total_cycles"] += cycles
        self.data["total_runtime_hours"] += hours
        self.save()

    # ─── Intelligence Methods ─────────────────────────────────────

    def best_strategy(self) -> str:
        """What strategy has the best success rate?"""
        best = None
        best_rate = 0
        for name, s in self.data["strategies"].items():
            if s["attempts"] > 0:
                rate = s["successes"] / s["attempts"]
                if rate > best_rate:
                    best_rate = rate
                    best = name
        return best or "content_creation"

    def best_niche(self) -> str:
        """Which niche generates the most revenue per content?"""
        best = None
        best_ratio = 0
        for name, n in self.data["niches"].items():
            if n["content_count"] > 0:
                ratio = n["revenue"] / n["content_count"]
                if ratio > best_ratio:
                    best_ratio = ratio
                    best = name
        return best or "AI productivity"

    def most_demanded_skill(self) -> str:
        """Which skill has the most freelance demand?"""
        best = None
        best_count = 0
        for skill, s in self.data["skills_demand"].items():
            if s["gigs_found"] > best_count:
                best_count = s["gigs_found"]
                best = skill
        return best or "python"

    def get_insights(self) -> str:
        """Generate a text summary of learnings."""
        lines = [
            f"## MoneyBot Brain — {self.data['total_cycles']} cycles, {self.data['total_runtime_hours']:.1f}h runtime",
            "",
        ]

        if self.data["strategies"]:
            lines.append("### Strategies")
            for name, s in sorted(self.data["strategies"].items(), key=lambda x: x[1]["revenue"], reverse=True):
                rate = s["successes"] / s["attempts"] * 100 if s["attempts"] else 0
                lines.append(f"- {name}: {rate:.0f}% success, €{s['revenue']:.2f} revenue")

        if self.data["niches"]:
            lines.append("\n### Best Niches")
            for name, n in sorted(self.data["niches"].items(), key=lambda x: x[1]["revenue"], reverse=True)[:5]:
                lines.append(f"- {name}: {n['content_count']} pieces, €{n['revenue']:.2f}")

        if self.data["skills_demand"]:
            lines.append("\n### Skill Demand")
            for skill, s in sorted(self.data["skills_demand"].items(), key=lambda x: x[1]["gigs_found"], reverse=True)[:5]:
                lines.append(f"- {skill}: {s['gigs_found']} gigs, {s['proposals_sent']} proposals")

        if self.data["failures"]:
            lines.append(f"\n### Recent Failures ({len(self.data['failures'])} total)")
            for f in self.data["failures"][-3:]:
                lines.append(f"- {f['action']}: {f['reason']}")

        return "\n".join(lines)

    def save_learnings_report(self):
        """Save a human-readable learnings report."""
        report = self.get_insights()
        with open(self.learnings_file, "w") as f:
            f.write(f"# MoneyBot Learnings\n\n")
            f.write(f"*Last updated: {datetime.now().isoformat()}*\n\n")
            f.write(report)
        logger.info(f"Learnings saved: {self.learnings_file}")
