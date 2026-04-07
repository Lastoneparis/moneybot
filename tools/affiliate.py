"""Affiliate link management tool."""

import os
from loguru import logger


AFFILIATE_NETWORKS = {
    "amazon": {
        "base_url": "https://www.amazon.com/dp/{asin}",
        "tag_param": "tag",
        "tag": os.getenv("AMAZON_AFFILIATE_TAG", "moneybot-20"),
    },
    "gumroad": {
        "base_url": "https://gumroad.com/l/{product_id}",
        "tag_param": "affiliate_id",
        "tag": "moneybot",
    },
}


class AffiliateTool:
    """Generate and track affiliate links."""

    def __init__(self):
        self.link_registry = {}

    def generate_link(self, network: str, product_id: str, campaign: str = "") -> str:
        """Generate an affiliate link."""
        config = AFFILIATE_NETWORKS.get(network)
        if not config:
            return f"https://{network}.com/?ref=moneybot&product={product_id}"

        if network == "amazon":
            url = f"{config['base_url'].format(asin=product_id)}?{config['tag_param']}={config['tag']}"
        else:
            url = f"{config['base_url'].format(product_id=product_id)}?{config['tag_param']}={config['tag']}"

        if campaign:
            url += f"&utm_campaign={campaign}"

        self.link_registry[product_id] = {
            "network": network,
            "url": url,
            "clicks": 0,
            "conversions": 0,
        }

        return url

    def get_stats(self) -> dict:
        """Get affiliate link statistics."""
        return {
            "total_links": len(self.link_registry),
            "links": self.link_registry,
        }

    def inject_links(self, content: str, product_map: dict[str, str]) -> str:
        """Replace [AFFILIATE: product] placeholders with actual links."""
        for product_name, product_id in product_map.items():
            placeholder = f"[AFFILIATE: {product_name}]"
            link = self.generate_link("amazon", product_id)
            content = content.replace(placeholder, f"[{product_name}]({link})")
        return content
