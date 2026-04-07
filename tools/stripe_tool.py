"""Stripe payment tool for revenue collection and creator split."""

import stripe
from loguru import logger
from config.settings import STRIPE_SECRET_KEY, STRIPE_CONNECT_ACCOUNT_ID, CREATOR_REVENUE_SHARE


class StripeTool:
    """Handle payments, revenue tracking, and creator revenue share via Stripe Connect."""

    def __init__(self):
        stripe.api_key = STRIPE_SECRET_KEY
        self.connect_account = STRIPE_CONNECT_ACCOUNT_ID

    async def create_payment_link(self, product_name: str, price_eur: float, user_id: int) -> dict:
        """Create a Stripe payment link for a product."""
        try:
            product = stripe.Product.create(
                name=product_name,
                metadata={"user_id": str(user_id), "source": "moneybot"},
            )

            price = stripe.Price.create(
                product=product.id,
                unit_amount=int(price_eur * 100),
                currency="eur",
            )

            link = stripe.PaymentLink.create(
                line_items=[{"price": price.id, "quantity": 1}],
                metadata={"user_id": str(user_id)},
            )

            return {
                "payment_link": link.url,
                "product_id": product.id,
                "price_eur": price_eur,
            }
        except Exception as e:
            logger.error(f"Stripe error: {e}")
            return {"error": str(e), "simulated_link": f"https://buy.stripe.com/moneybot_{user_id}"}

    async def process_split(self, amount_eur: float, user_id: int) -> dict:
        """Process revenue split: 85% to user, 15% to creator."""
        user_amount = round(amount_eur * (1 - CREATOR_REVENUE_SHARE), 2)
        creator_amount = round(amount_eur * CREATOR_REVENUE_SHARE, 2)

        try:
            if self.connect_account:
                transfer = stripe.Transfer.create(
                    amount=int(creator_amount * 100),
                    currency="eur",
                    destination=self.connect_account,
                    metadata={"user_id": str(user_id), "type": "creator_share"},
                )
                return {
                    "user_amount": user_amount,
                    "creator_amount": creator_amount,
                    "transfer_id": transfer.id,
                }
        except Exception as e:
            logger.warning(f"Stripe transfer failed (simulating): {e}")

        return {
            "user_amount": user_amount,
            "creator_amount": creator_amount,
            "status": "simulated",
        }

    async def get_balance(self) -> dict:
        """Get current Stripe balance."""
        try:
            balance = stripe.Balance.retrieve()
            available = sum(b.amount for b in balance.available) / 100
            pending = sum(b.amount for b in balance.pending) / 100
            return {"available_eur": available, "pending_eur": pending}
        except Exception as e:
            return {"error": str(e), "available_eur": 0, "pending_eur": 0}
