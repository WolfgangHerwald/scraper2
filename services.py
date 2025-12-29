"""
External Services
=================
Web search, page fetching, and LLM calls.
"""

import json
import re
import time
import random
import requests
from typing import Any, Optional, Union
from models import SearchResult


# -----------------------------------------------------------------------------
# CONFIGURATION
# -----------------------------------------------------------------------------

import os
from pathlib import Path

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    env_path = Path(__file__).parent / '.env'
    load_dotenv(dotenv_path=env_path)
except ImportError:
    print("[WARN] python-dotenv not installed. Install with: pip install python-dotenv")
    print("[WARN] Falling back to system environment variables")

SERPER_API_KEY = os.getenv("SERPER_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# Model configuration with fallbacks
DEFAULT_MODEL = "gpt-5"
MODEL_QUERY_GEN = os.getenv("MODEL_QUERY_GEN", DEFAULT_MODEL)
MODEL_RELEVANCE = os.getenv("MODEL_RELEVANCE", DEFAULT_MODEL)
MODEL_EXTRACTION = os.getenv("MODEL_EXTRACTION", DEFAULT_MODEL)

# Per-business-case model overrides
MODEL_K12_QUERY_GEN = os.getenv("MODEL_K12_QUERY_GEN", MODEL_QUERY_GEN)
MODEL_K12_RELEVANCE = os.getenv("MODEL_K12_RELEVANCE", MODEL_RELEVANCE)
MODEL_K12_EXTRACTION = os.getenv("MODEL_K12_EXTRACTION", MODEL_EXTRACTION)

MODEL_INTL_QUERY_GEN = os.getenv("MODEL_INTL_QUERY_GEN", MODEL_QUERY_GEN)
MODEL_INTL_RELEVANCE = os.getenv("MODEL_INTL_RELEVANCE", MODEL_RELEVANCE)
MODEL_INTL_EXTRACTION = os.getenv("MODEL_INTL_EXTRACTION", MODEL_EXTRACTION)

MODEL_COLLEGE_QUERY_GEN = os.getenv("MODEL_COLLEGE_QUERY_GEN", MODEL_QUERY_GEN)
MODEL_COLLEGE_RELEVANCE = os.getenv("MODEL_COLLEGE_RELEVANCE", MODEL_RELEVANCE)
MODEL_COLLEGE_EXTRACTION = os.getenv("MODEL_COLLEGE_EXTRACTION", MODEL_EXTRACTION)

MODEL_TUTOR_QUERY_GEN = os.getenv("MODEL_TUTOR_QUERY_GEN", MODEL_QUERY_GEN)
MODEL_TUTOR_RELEVANCE = os.getenv("MODEL_TUTOR_RELEVANCE", MODEL_RELEVANCE)
MODEL_TUTOR_EXTRACTION = os.getenv("MODEL_TUTOR_EXTRACTION", MODEL_EXTRACTION)

MODEL_COOP_QUERY_GEN = os.getenv("MODEL_COOP_QUERY_GEN", MODEL_QUERY_GEN)
MODEL_COOP_RELEVANCE = os.getenv("MODEL_COOP_RELEVANCE", MODEL_RELEVANCE)
MODEL_COOP_EXTRACTION = os.getenv("MODEL_COOP_EXTRACTION", MODEL_EXTRACTION)

# Service tier configuration
SERVICE_TIER = os.getenv("SERVICE_TIER", "flex")

# Email configuration
EMAIL_FROM = os.getenv("EMAIL_FROM", "")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD", "")


# -----------------------------------------------------------------------------
# USER AGENTS (rotate to avoid blocks)
# -----------------------------------------------------------------------------

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36 Edg/119.0.0.0",
]

_last_request_time = 0.0
REQUEST_DELAY = 0.05  # 50ms between requests


def _get_headers() -> dict:
    """Get headers with rotated user agent."""
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }


def _rate_limit():
    """Tiny delay between requests."""
    global _last_request_time
    elapsed = time.time() - _last_request_time
    if elapsed < REQUEST_DELAY:
        time.sleep(REQUEST_DELAY - elapsed)
    _last_request_time = time.time()


# -----------------------------------------------------------------------------
# WEB SEARCH (SERPER)
# -----------------------------------------------------------------------------

def search_web(query: str, num_results: int = 10) -> list[SearchResult]:
    """
    Search the web using Serper API.
    
    Returns SearchResult objects with all available fields:
    - url, title, snippet (always present)
    - position (rank in results)
    - domain (extracted from URL)
    - date (if Serper provides it)
    """
    if not SERPER_API_KEY:
        print(f"[STUB] search_web({query!r}) - set SERPER_API_KEY to enable")
        return []
    
    _rate_limit()
    
    response = requests.post(
        "https://google.serper.dev/search",
        headers={"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"},
        json={"q": query, "num": num_results},
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    
    results = []
    for item in data.get("organic", []):
        url = item.get("link", "")
        
        # Extract domain from URL
        domain = None
        if url:
            match = re.search(r'https?://([^/]+)', url)
            if match:
                domain = match.group(1).replace('www.', '')
        
        results.append(SearchResult(
            url=url,
            title=item.get("title", ""),
            snippet=item.get("snippet", ""),
            position=item.get("position"),
            domain=domain,
            date=item.get("date"),
        ))
    
    return results


# -----------------------------------------------------------------------------
# PAGE FETCHING
# -----------------------------------------------------------------------------

def fetch_page(url: str, timeout: int = 15) -> Optional[str]:
    """
    Fetch raw HTML from a URL.
    Returns None on any error.
    """
    _rate_limit()
    
    try:
        response = requests.get(url, headers=_get_headers(), timeout=timeout)
        response.raise_for_status()
        return response.text
    except Exception as e:
        print(f"[WARN] Failed to fetch {url}: {e}")
        return None


# -----------------------------------------------------------------------------
# LLM CALLS (OpenAI GPT-5 Responses API)
# -----------------------------------------------------------------------------

def _extract_output_text(resp_json: dict) -> str:
    """
    Responses API returns rich output. Prefer the convenience field if present,
    otherwise walk the output structure.
    """
    if isinstance(resp_json, dict) and isinstance(resp_json.get("output_text"), str):
        return resp_json["output_text"]
    
    chunks: list[str] = []
    for item in resp_json.get("output", []) or []:
        if item.get("type") == "message":
            for part in item.get("content", []) or []:
                if part.get("type") in ("output_text", "text") and isinstance(part.get("text"), str):
                    chunks.append(part["text"])
    return "".join(chunks).strip()


def call_llm(prompt: str, model: str = "gpt-5", max_output_tokens: int = 2000, service_tier: str = None) -> str:
    """
    Text generation via OpenAI Responses API.

    Notes:
    - GPT-5 reasoning models reject sampling params like temperature.
    - max_output_tokens caps visible output + reasoning tokens.
    - service_tier: "auto" (default routing) or "flex" (lower cost, longer queue)
    """
    if not OPENAI_API_KEY:
        print("[STUB] call_llm() - set OPENAI_API_KEY to enable")
        return ""

    service_tier = service_tier or SERVICE_TIER

    payload: dict[str, Any] = {
        "model": model,
        "input": [{"role": "user", "content": prompt}],
        "max_output_tokens": max_output_tokens,
        "reasoning": {"effort": "medium"},
        "service_tier": service_tier,
    }

    response = requests.post(
        "https://api.openai.com/v1/responses",
        headers={
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=60,
    )
    response.raise_for_status()
    return _extract_output_text(response.json())


def call_llm_json(
    prompt: str,
    model: str = "gpt-5",
    max_output_tokens: int = 4000,
    service_tier: str = None,
    max_retries: int = 2,
) -> Union[dict, list]:
    """
    LLM call expecting JSON output using JSON mode via Responses API.

    JSON mode guarantees valid JSON. By design, json_object returns an OBJECT.
    If you need a top-level array, wrap it: {"items": [...]}.

    Args:
        service_tier: "auto" (default routing) or "flex" (lower cost, longer queue)
        max_retries: Number of retries on JSON parsing failures
    """
    if not OPENAI_API_KEY:
        print("[STUB] call_llm_json() - set OPENAI_API_KEY to enable")
        return {}

    service_tier = service_tier or SERVICE_TIER

    for attempt in range(max_retries + 1):
        payload: dict[str, Any] = {
            "model": model,
            "input": [{"role": "user", "content": prompt}],
            "max_output_tokens": max_output_tokens,
            "reasoning": {"effort": "medium"},
            "text": {"format": {"type": "json_object"}},
            "service_tier": service_tier,
        }

        try:
            response = requests.post(
                "https://api.openai.com/v1/responses",
                headers={
                    "Authorization": f"Bearer {OPENAI_API_KEY}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=90,
            )
            response.raise_for_status()
            content = _extract_output_text(response.json())

            # JSON mode should return valid JSON, but keep fallback parsing
            try:
                return json.loads(content)
            except json.JSONDecodeError as e:
                # Try markdown code block extraction
                match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", content)
                if match:
                    try:
                        return json.loads(match.group(1))
                    except json.JSONDecodeError:
                        pass

                # Try finding JSON object/array
                match = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", content)
                if match:
                    try:
                        return json.loads(match.group(1))
                    except json.JSONDecodeError:
                        pass

                # Log error details
                print(f"[ERROR] JSON parse failed (attempt {attempt + 1}/{max_retries + 1}): {e}")
                print(f"[DEBUG] Response length: {len(content)} chars")
                print(f"[DEBUG] First 500 chars: {content[:500]}")
                print(f"[DEBUG] Last 500 chars: {content[-500:]}")

                # If this isn't the last attempt, retry
                if attempt < max_retries:
                    print(f"[INFO] Retrying LLM call...")
                    time.sleep(2)  # Brief delay before retry
                    continue
                else:
                    print("[ERROR] Max retries exhausted. Returning empty dict.")
                    return {}

        except requests.exceptions.RequestException as e:
            print(f"[ERROR] API request failed (attempt {attempt + 1}/{max_retries + 1}): {e}")
            if attempt < max_retries:
                print(f"[INFO] Retrying API request...")
                time.sleep(2)
                continue
            else:
                print("[ERROR] Max retries exhausted. Returning empty dict.")
                return {}

    return {}


# -----------------------------------------------------------------------------
# EMAIL SENDING
# -----------------------------------------------------------------------------

def send_email_with_attachment(
    to_emails: list[str],
    subject: str,
    body: str,
    attachment_path: str
) -> bool:
    """
    Send email with CSV attachment using Gmail SMTP.

    Args:
        to_emails: List of recipient email addresses
        subject: Email subject line
        body: Email body text
        attachment_path: Path to CSV file to attach

    Returns:
        True if sent successfully, False otherwise
    """
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText
    from email.mime.base import MIMEBase
    from email import encoders

    if not EMAIL_FROM or not EMAIL_PASSWORD:
        print("[WARN] Email credentials not configured in .env file")
        return False

    try:
        # Create message
        msg = MIMEMultipart()
        msg['From'] = EMAIL_FROM
        msg['To'] = ', '.join(to_emails)
        msg['Subject'] = subject

        # Add body
        msg.attach(MIMEText(body, 'plain'))

        # Attach CSV file
        with open(attachment_path, 'rb') as f:
            part = MIMEBase('application', 'octet-stream')
            part.set_payload(f.read())

        encoders.encode_base64(part)
        filename = os.path.basename(attachment_path)
        part.add_header('Content-Disposition', f'attachment; filename= {filename}')
        msg.attach(part)

        # Connect to Gmail SMTP
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(EMAIL_FROM, EMAIL_PASSWORD)

        # Send email
        text = msg.as_string()
        server.sendmail(EMAIL_FROM, to_emails, text)
        server.quit()

        print(f"✓ Email sent to {', '.join(to_emails)} with attachment: {filename}")
        return True

    except Exception as e:
        print(f"[ERROR] Failed to send email: {e}")
        return False
