"""EmailAgent — Sends real cold emails to land freelance contracts.

Uses Brevo API (transactional email) to:
1. Send personalized proposals to job posters
2. Follow up after 48h if no response
3. Reply to conversations
4. Deliver completed work to clients
"""

import os
import json
import httpx
from datetime import datetime
from pathlib import Path
from loguru import logger

BREVO_API_KEY = os.getenv("BREVO_API_KEY", "")
SENDER_EMAIL = "hugo@foncier365.com"  # Use your verified Brevo sender
SENDER_NAME = "Hugo M. — AI & Automation Expert"

OUTPUT_DIR = Path(__file__).parent.parent / "output"
SENT_LOG = OUTPUT_DIR / "emails_sent.json"


class EmailAgent:
    """Send real emails to land freelance contracts."""

    def __init__(self, api_key: str = "", sender_email: str = "", sender_name: str = ""):
        self.api_key = api_key or BREVO_API_KEY
        self.sender_email = sender_email or SENDER_EMAIL
        self.sender_name = sender_name or SENDER_NAME
        self.client = httpx.AsyncClient(timeout=15)
        self.sent_emails = self._load_sent()
        self.enabled = bool(self.api_key)

        if self.enabled:
            logger.info(f"EmailAgent ready (sender: {self.sender_email})")
        else:
            logger.warning("EmailAgent disabled — no BREVO_API_KEY")

    def _load_sent(self):
        if SENT_LOG.exists():
            with open(SENT_LOG) as f:
                return json.load(f)
        return []

    def _save_sent(self):
        with open(SENT_LOG, "w") as f:
            json.dump(self.sent_emails, f, indent=2)

    async def send_proposal(self, to_email: str, to_name: str, subject: str,
                            proposal_text: str, job_context: str = "") -> dict:
        """Send a freelance proposal email."""
        if not self.enabled:
            return {"error": "Email not configured", "simulated": True}

        # Don't email the same person twice for the same job
        email_key = f"{to_email}:{subject[:30]}"
        if any(s.get("key") == email_key for s in self.sent_emails):
            logger.info(f"Already emailed {to_email} for this job, skipping")
            return {"skipped": True, "reason": "already_sent"}

        # Build professional HTML email
        html = f"""
        <div style="font-family: Arial, sans-serif; max-width: 600px; line-height: 1.6; color: #333;">
            <p>Hi{' ' + to_name if to_name else ''},</p>

            {self._markdown_to_html(proposal_text)}

            <p style="margin-top: 20px;">Best regards,<br>
            <strong>{self.sender_name}</strong><br>
            <span style="color: #666; font-size: 13px;">
                Python · AI/ML · Automation · Web Scraping · API Integration<br>
                Available for immediate start · Timezone flexible
            </span></p>
        </div>
        """

        try:
            resp = await self.client.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={
                    "api-key": self.api_key,
                    "Content-Type": "application/json",
                },
                json={
                    "sender": {"name": self.sender_name, "email": self.sender_email},
                    "to": [{"email": to_email, "name": to_name or to_email.split("@")[0]}],
                    "subject": subject,
                    "htmlContent": html,
                    "tags": ["moneybot", "freelance"],
                },
            )

            if resp.status_code in (200, 201):
                result = resp.json()
                record = {
                    "key": email_key,
                    "to": to_email,
                    "subject": subject,
                    "sent_at": datetime.now().isoformat(),
                    "message_id": result.get("messageId", ""),
                    "status": "sent",
                }
                self.sent_emails.append(record)
                self._save_sent()
                logger.info(f"EMAIL SENT → {to_email}: {subject}")
                return {"sent": True, "to": to_email, "subject": subject}
            else:
                error = resp.text[:200]
                logger.error(f"Email failed ({resp.status_code}): {error}")
                return {"error": error, "status_code": resp.status_code}

        except Exception as e:
            logger.error(f"Email error: {e}")
            return {"error": str(e)}

    async def send_work_delivery(self, to_email: str, to_name: str,
                                  work_description: str, files_info: str = "") -> dict:
        """Send completed work to a client."""
        if not self.enabled:
            return {"error": "Email not configured"}

        subject = f"Work Delivered — {work_description[:50]}"
        html = f"""
        <div style="font-family: Arial, sans-serif; max-width: 600px; line-height: 1.6; color: #333;">
            <p>Hi {to_name},</p>

            <p>Great news — the work is complete! Here's a summary of what was delivered:</p>

            <div style="background: #f5f5f5; padding: 15px; border-radius: 8px; margin: 15px 0;">
                {self._markdown_to_html(work_description)}
            </div>

            {f'<p><strong>Files:</strong> {files_info}</p>' if files_info else ''}

            <p>Please let me know if you'd like any revisions or have questions.</p>

            <p>Best,<br><strong>{self.sender_name}</strong></p>
        </div>
        """

        try:
            resp = await self.client.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={"api-key": self.api_key, "Content-Type": "application/json"},
                json={
                    "sender": {"name": self.sender_name, "email": self.sender_email},
                    "to": [{"email": to_email, "name": to_name}],
                    "subject": subject,
                    "htmlContent": html,
                    "tags": ["moneybot", "delivery"],
                },
            )
            if resp.status_code in (200, 201):
                logger.info(f"WORK DELIVERED → {to_email}")
                return {"sent": True, "to": to_email}
            return {"error": resp.text[:200]}
        except Exception as e:
            return {"error": str(e)}

    def get_stats(self) -> dict:
        return {
            "total_sent": len(self.sent_emails),
            "recent": self.sent_emails[-5:] if self.sent_emails else [],
        }

    def _markdown_to_html(self, text: str) -> str:
        """Basic markdown to HTML."""
        import re
        text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
        text = re.sub(r'\*(.+?)\*', r'<em>\1</em>', text)
        paragraphs = text.split('\n\n')
        html = ''.join(f'<p>{p.strip()}</p>' for p in paragraphs if p.strip())
        return html

    async def close(self):
        await self.client.aclose()
