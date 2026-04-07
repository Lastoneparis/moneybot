"""Subscription management — €5.99/month via Stripe."""

import os
import json
import hashlib
import time
from pathlib import Path
from loguru import logger

import stripe

MONEYBOT_DIR = Path.home() / ".moneybot"
LICENSE_FILE = MONEYBOT_DIR / "license.json"
TRIAL_DAYS = 7
SUBSCRIPTION_PRICE_EUR = 5.99

# Creator's Stripe account — this is where subscriptions go
CREATOR_STRIPE_KEY = os.getenv("STRIPE_SECRET_KEY", "")


class SubscriptionManager:
    """Handle MoneyBot subscription (€5.99/month)."""

    def __init__(self):
        MONEYBOT_DIR.mkdir(exist_ok=True)
        stripe.api_key = CREATOR_STRIPE_KEY

    def check_license(self) -> dict:
        """Check if user has valid license."""
        if not LICENSE_FILE.exists():
            return {"valid": False, "reason": "no_license", "trial_available": True}

        with open(LICENSE_FILE) as f:
            license_data = json.load(f)

        # Check trial
        if license_data.get("type") == "trial":
            created = license_data.get("created_at", 0)
            elapsed_days = (time.time() - created) / 86400
            if elapsed_days < TRIAL_DAYS:
                return {
                    "valid": True,
                    "type": "trial",
                    "days_remaining": int(TRIAL_DAYS - elapsed_days),
                }
            else:
                return {"valid": False, "reason": "trial_expired", "trial_available": False}

        # Check paid subscription
        if license_data.get("type") == "paid":
            # Verify with Stripe (with 7-day offline grace)
            last_check = license_data.get("last_verified", 0)
            grace_seconds = 7 * 86400  # 7 day offline grace
            if time.time() - last_check < grace_seconds:
                return {"valid": True, "type": "paid", "subscription_id": license_data.get("subscription_id")}

            # Try to verify online
            sub_id = license_data.get("subscription_id")
            if sub_id and CREATOR_STRIPE_KEY:
                try:
                    sub = stripe.Subscription.retrieve(sub_id)
                    if sub.status in ("active", "trialing"):
                        license_data["last_verified"] = time.time()
                        self._save_license(license_data)
                        return {"valid": True, "type": "paid", "status": sub.status}
                    else:
                        return {"valid": False, "reason": f"subscription_{sub.status}"}
                except Exception as e:
                    # Can't verify — use grace period
                    if time.time() - last_check < grace_seconds:
                        return {"valid": True, "type": "paid", "offline_grace": True}
                    return {"valid": False, "reason": "verification_failed"}

        return {"valid": False, "reason": "invalid_license"}

    def start_trial(self) -> dict:
        """Start a 7-day free trial."""
        license_data = {
            "type": "trial",
            "created_at": time.time(),
            "machine_id": self._machine_id(),
        }
        self._save_license(license_data)
        logger.info("Trial started (7 days free)")
        return {"valid": True, "type": "trial", "days_remaining": TRIAL_DAYS}

    def create_checkout_url(self) -> str:
        """Create a Stripe Checkout session for subscription."""
        if not CREATOR_STRIPE_KEY:
            return ""

        try:
            # Find or create subscription product
            products = stripe.Product.list(limit=10)
            sub_product = None
            for p in products:
                if p.metadata.get("moneybot_subscription"):
                    sub_product = p
                    break

            if not sub_product:
                sub_product = stripe.Product.create(
                    name="MoneyBot — Monthly Subscription",
                    description="Autonomous AI agent that makes money for you 24/7. €5.99/month.",
                    metadata={"moneybot_subscription": "true"},
                )

            # Find or create recurring price
            prices = stripe.Price.list(product=sub_product.id)
            sub_price = None
            for pr in prices:
                if pr.recurring and pr.unit_amount == int(SUBSCRIPTION_PRICE_EUR * 100):
                    sub_price = pr
                    break

            if not sub_price:
                sub_price = stripe.Price.create(
                    product=sub_product.id,
                    unit_amount=int(SUBSCRIPTION_PRICE_EUR * 100),
                    currency="eur",
                    recurring={"interval": "month"},
                )

            # Create checkout session
            session = stripe.checkout.Session.create(
                line_items=[{"price": sub_price.id, "quantity": 1}],
                mode="subscription",
                success_url="https://moneybot.app/success?session_id={CHECKOUT_SESSION_ID}",
                cancel_url="https://moneybot.app/cancel",
                metadata={"machine_id": self._machine_id()},
            )

            return session.url

        except stripe.StripeError as e:
            logger.error(f"Stripe checkout error: {e}")
            return ""

    def activate_subscription(self, subscription_id: str):
        """Activate a paid subscription."""
        license_data = {
            "type": "paid",
            "subscription_id": subscription_id,
            "created_at": time.time(),
            "last_verified": time.time(),
            "machine_id": self._machine_id(),
        }
        self._save_license(license_data)
        logger.info(f"Subscription activated: {subscription_id}")

    def _save_license(self, data: dict):
        with open(LICENSE_FILE, "w") as f:
            json.dump(data, f, indent=2)
        os.chmod(LICENSE_FILE, 0o600)

    def _machine_id(self) -> str:
        import platform
        info = f"{platform.node()}-{platform.machine()}-{os.getlogin()}"
        return hashlib.sha256(info.encode()).hexdigest()[:16]
