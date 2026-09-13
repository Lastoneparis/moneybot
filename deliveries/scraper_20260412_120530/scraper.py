#!/usr/bin/env python3
"""Amazon ASIN price scraper with history tracking."""

from __future__ import annotations

import argparse
import csv
import json
import logging
import random
import re
import sys
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
]

ACCEPT_LANGUAGES = ["en-US,en;q=0.9", "en-GB,en;q=0.9", "en;q=0.8"]

PRICE_SELECTORS = [
    ("span.a-price span.a-offscreen", "text"),
    ("span#priceblock_ourprice", "text"),
    ("span#priceblock_dealprice", "text"),
    ("span#priceblock_saleprice", "text"),
    ("span.priceToPay span.a-offscreen", "text"),
    ("span.apexPriceToPay span.a-offscreen", "text"),
]

TITLE_SELECTORS = ["#productTitle", "#title"]
AVAILABILITY_SELECTORS = ["#availability span", "#availability"]
RATING_SELECTORS = ["span.a-icon-alt", "#acrPopover"]

log = logging.getLogger("amazon_scraper")


@dataclass
class ProductRecord:
    asin: str
    url: str
    title: str | None
    price: float | None
    currency: str | None
    raw_price: str | None
    availability: str | None
    rating: str | None
    scraped_at: str
    status: str
    error: str | None = None


class RateLimiter:
    def __init__(self, min_delay: float, max_delay: float) -> None:
        self.min_delay = min_delay
        self.max_delay = max_delay
        self._last: float = 0.0

    def wait(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last
        target = random.uniform(self.min_delay, self.max_delay)
        if elapsed < target:
            time.sleep(target - elapsed)
        self._last = time.monotonic()


class RobotsChecker:
    def __init__(self, base_url: str, user_agent: str) -> None:
        self.base_url = base_url
        self.user_agent = user_agent
        self._rp: RobotFileParser | None = None

    def load(self) -> None:
        rp = RobotFileParser()
        robots_url = urljoin(self.base_url, "/robots.txt")
        try:
            with httpx.Client(timeout=10.0, follow_redirects=True) as client:
                resp = client.get(robots_url, headers={"User-Agent": self.user_agent})
                if resp.status_code == 200:
                    rp.parse(resp.text.splitlines())
                else:
                    log.warning("robots.txt returned %s; defaulting to allow", resp.status_code)
                    rp.parse([])
        except httpx.HTTPError as exc:
            log.warning("Failed to fetch robots.txt (%s); defaulting to allow", exc)
            rp.parse([])
        self._rp = rp

    def can_fetch(self, url: str) -> bool:
        if self._rp is None:
            self.load()
        assert self._rp is not None
        return self._rp.can_fetch(self.user_agent, url)


def build_headers() -> dict[str, str]:
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": random.choice(ACCEPT_LANGUAGES),
        "Accept-Encoding": "gzip, deflate, br",
        "DNT": "1",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Cache-Control": "max-age=0",
    }


def extract_text(soup: BeautifulSoup, selectors: list[str]) -> str | None:
    for sel in selectors:
        node = soup.select_one(sel)
        if node:
            text = node.get_text(strip=True)
            if text:
                return text
    return None


def extract_price(soup: BeautifulSoup) -> tuple[str | None, float | None, str | None]:
    for selector, _mode in PRICE_SELECTORS:
        node = soup.select_one(selector)
        if not node:
            continue
        raw = node.get_text(strip=True)
        if not raw:
            continue
        currency, amount = parse_price(raw)
        if amount is not None:
            return raw, amount, currency
    return None, None, None


def parse_price(raw: str) -> tuple[str | None, float | None]:
    match = re.search(r"([^\d\s.,]+)?\s*([\d]{1,3}(?:[,.\s]\d{3})*(?:[.,]\d{1,2})?)", raw)
    if not match:
        return None, None
    currency = (match.group(1) or "").strip() or None
    number = match.group(2).replace(" ", "")
    if "," in number and "." in number:
        if number.rfind(",") > number.rfind("."):
            number = number.replace(".", "").replace(",", ".")
        else:
            number = number.replace(",", "")
    elif "," in number:
        if re.match(r"^\d{1,3}(,\d{3})+$", number):
            number = number.replace(",", "")
        else:
            number = number.replace(",", ".")
    try:
        return currency, float(number)
    except ValueError:
        return currency, None


def parse_product(asin: str, url: str, html: str) -> ProductRecord:
    soup = BeautifulSoup(html, "html.parser")

    if soup.select_one("form[action*='validateCaptcha']"):
        return ProductRecord(
            asin=asin, url=url, title=None, price=None, currency=None,
            raw_price=None, availability=None, rating=None,
            scraped_at=datetime.now(timezone.utc).isoformat(),
            status="captcha", error="Captcha challenge encountered",
        )

    title = extract_text(soup, TITLE_SELECTORS)
    raw_price, price, currency = extract_price(soup)
    availability = extract_text(soup, AVAILABILITY_SELECTORS)
    rating = extract_text(soup, RATING_SELECTORS)

    status = "ok" if title or price is not None else "empty"
    return ProductRecord(
        asin=asin,
        url=url,
        title=title,
        price=price,
        currency=currency,
        raw_price=raw_price,
        availability=availability,
        rating=rating,
        scraped_at=datetime.now(timezone.utc).isoformat(),
        status=status,
        error=None if status == "ok" else "No product data extracted",
    )


def fetch_with_httpx(client: httpx.Client, url: str, retries: int) -> str | None:
    backoff = 2.0
    for attempt in range(1, retries + 1):
        try:
            resp = client.get(url, headers=build_headers())
            if resp.status_code == 200:
                return resp.text
            if resp.status_code in (503, 429, 403):
                log.warning("HTTP %s for %s (attempt %d/%d)", resp.status_code, url, attempt, retries)
            else:
                log.warning("Unexpected status %s for %s", resp.status_code, url)
                return None
        except httpx.HTTPError as exc:
            log.warning("HTTP error for %s (attempt %d/%d): %s", url, attempt, retries, exc)
        time.sleep(backoff + random.uniform(0, 1.0))
        backoff *= 2
    return None


def fetch_with_playwright(url: str, timeout_ms: int = 30000) -> str | None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        log.error("playwright not installed; run `pip install playwright && playwright install chromium`")
        return None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(user_agent=random.choice(USER_AGENTS))
            page = context.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            page.wait_for_timeout(1500)
            html = page.content()
            browser.close()
            return html
    except Exception as exc:
        log.error("Playwright failed for %s: %s", url, exc)
        return None


def needs_js(html: str) -> bool:
    lowered = html.lower()
    markers = ["enable javascript", "validatecaptcha", "robot check"]
    return any(m in lowered for m in markers)


def scrape_asins(
    asins: list[str],
    domain: str,
    use_playwright: bool,
    retries: int,
    limiter: RateLimiter,
    robots: RobotsChecker,
) -> list[ProductRecord]:
    results: list[ProductRecord] = []
    base = f"https://{domain}"
    total = len(asins)

    with httpx.Client(
        timeout=20.0,
        follow_redirects=True,
        http2=True,
    ) as client:
        for idx, asin in enumerate(asins, start=1):
            url = f"{base}/dp/{asin}"
            log.info("[%d/%d] Scraping %s", idx, total, asin)

            if not robots.can_fetch(url):
                log.warning("Blocked by robots.txt: %s", url)
                results.append(ProductRecord(
                    asin=asin, url=url, title=None, price=None, currency=None,
                    raw_price=None, availability=None, rating=None,
                    scraped_at=datetime.now(timezone.utc).isoformat(),
                    status="blocked", error="Disallowed by robots.txt",
                ))
                continue

            limiter.wait()
            html = fetch_with_httpx(client, url, retries=retries)

            if (html is None or needs_js(html)) and use_playwright:
                log.info("Falling back to playwright for %s", asin)
                html = fetch_with_playwright(url)

            if html is None:
                results.append(ProductRecord(
                    asin=asin, url=url, title=None, price=None, currency=None,
                    raw_price=None, availability=None, rating=None,
                    scraped_at=datetime.now(timezone.utc).isoformat(),
                    status="failed", error="Fetch failed after retries",
                ))
                continue

            record = parse_product(asin, url, html)
            log.info("  -> %s | price=%s %s", record.status, record.price, record.currency or "")
            results.append(record)

    return results


def load_asins(args: argparse.Namespace) -> list[str]:
    asins: list[str] = []
    if args.asins:
        asins.extend(args.asins)
    if args.input:
        path = Path(args.input)
        if not path.exists():
            raise FileNotFoundError(f"Input file not found: {path}")
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                asins.append(line)
    seen: set[str] = set()
    unique: list[str] = []
    for a in asins:
        if a not in seen:
            seen.add(a)
            unique.append(a)
    return unique


def load_history(path: Path) -> dict[str, list[dict]]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text())
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        log.warning("Could not parse existing history at %s; starting fresh", path)
    return {}


def update_history(history: dict[str, list[dict]], records: list[ProductRecord]) -> None:
    for r in records:
        if r.status != "ok" or r.price is None:
            continue
        entry = {"scraped_at": r.scraped_at, "price": r.price, "currency": r.currency}
        history.setdefault(r.asin, []).append(entry)


def write_csv(path: Path, records: list[ProductRecord]) -> None:
    fields = list(asdict(records[0]).keys()) if records else [
        "asin", "url", "title", "price", "currency", "raw_price",
        "availability", "rating", "scraped_at", "status", "error",
    ]
    write_header = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        if write_header:
            writer.writeheader()
        for r in records:
            writer.writerow(asdict(r))


def write_json(path: Path, records: list[ProductRecord]) -> None:
    payload = [asdict(r) for r in records]
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False))


def write_history(path: Path, history: dict[str, list[dict]]) -> None:
    path.write_text(json.dumps(history, indent=2, ensure_ascii=False))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape Amazon product prices by ASIN.")
    parser.add_argument("asins", nargs="*", help="ASINs to scrape (space-separated)")
    parser.add_argument("-i", "--input", help="File with one ASIN per line")
    parser.add_argument("-d", "--domain", default="www.amazon.com", help="Amazon domain (default: www.amazon.com)")
    parser.add_argument("-o", "--output-dir", default="output", help="Directory for output files")
    parser.add_argument("--csv", default="prices.csv", help="CSV filename (appended to)")
    parser.add_argument("--json", dest="json_file", default="prices.json", help="JSON filename (overwritten)")
    parser.add_argument("--history", default="price_history.json", help="Price history filename")
    parser.add_argument("--min-delay", type=float, default=1.0, help="Minimum delay between requests (s)")
    parser.add_argument("--max-delay", type=float, default=2.0, help="Maximum delay between requests (s)")
    parser.add_argument("--retries", type=int, default=3, help="HTTP retries per ASIN")
    parser.add_argument("--playwright", action="store_true", help="Enable playwright fallback for JS pages")
    parser.add_argument("--ignore-robots", action="store_true", help="Skip robots.txt check (not recommended)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose logging")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    try:
        asins = load_asins(args)
    except FileNotFoundError as exc:
        log.error(str(exc))
        return 2

    if not asins:
        log.error("No ASINs provided. Pass them as arguments or via --input.")
        return 2

    log.info("Loaded %d unique ASIN(s) from domain %s", len(asins), args.domain)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / args.csv
    json_path = out_dir / args.json_file
    history_path = out_dir / args.history

    limiter = RateLimiter(args.min_delay, args.max_delay)

    class AllowAll(RobotsChecker):
        def can_fetch(self, url: str) -> bool:
            return True

    robots: RobotsChecker = (
        AllowAll(f"https://{args.domain}", USER_AGENTS[0])
        if args.ignore_robots
        else RobotsChecker(f"https://{args.domain}", USER_AGENTS[0])
    )
    if not args.ignore_robots:
        robots.load()

    records = scrape_asins(
        asins=asins,
        domain=args.domain,
        use_playwright=args.playwright,
        retries=args.retries,
        limiter=limiter,
        robots=robots,
    )

    write_csv(csv_path, records)
    write_json(json_path, records)

    history = load_history(history_path)
    update_history(history, records)
    write_history(history_path, history)

    ok = sum(1 for r in records if r.status == "ok")
    log.info("Done. %d/%d succeeded. CSV=%s JSON=%s history=%s",
             ok, len(records), csv_path, json_path, history_path)
    return 0 if ok > 0 else 1


if __name__ == "__main__":
    sys.exit(main())