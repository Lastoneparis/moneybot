# Web Scraper

## Client Request
Build a Python script that scrapes product prices from Amazon given a list of ASINs, saves results to CSV with price history tracking

## Setup
```bash
pip install -r requirements.txt
python -m playwright install chromium  # Only if JS rendering needed
```

## Usage
```bash
python scraper.py
```

## Output
- `output.csv` — Results in CSV format
- `output.json` — Results in JSON format

## Notes
- Includes rate limiting (1-2s between requests)
- Handles errors and retries automatically
- Rotates User-Agent headers
