"""Local web page reader and Playwright/Chromium browser helper (with prompt-injection guard)."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from bs4 import BeautifulSoup

from app.automation.browser.interfaces import sanitize_untrusted_web_text
from app.security.permissions import ActionRequest, PermissionGuard, RiskLevel


class LocalWebTools:
    """Fast webpage text reader (httpx+bs4) and guarded Playwright Chromium page inspector."""

    def __init__(self, permission_guard: PermissionGuard) -> None:
        self._guard = permission_guard

    def fetch_webpage_sync(self, url: str, *, max_chars: int = 4000) -> dict[str, Any]:
        """Fetch and extract readable text from an http/https URL with prompt-injection checks."""
        cleaned = url.strip()
        if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
            return {"ok": False, "message": "Only http:// and https:// URLs are allowed."}

        self._guard.authorize_or_raise(
            ActionRequest(
                domain="browser",
                action="fetch_webpage",
                description=f"Read webpage text: {cleaned}",
                risk=RiskLevel.LOW,
                metadata={"url": cleaned},
            )
        )
        try:
            with httpx.Client(timeout=12.0, follow_redirects=True, headers={"User-Agent": "JARVIS-Assistant/0.1"}) as client:
                resp = client.get(cleaned)
                resp.raise_for_status()
                html = resp.text
        except httpx.HTTPError as exc:
            return {"ok": False, "url": cleaned, "message": f"HTTP fetch failed: {exc}"}

        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "noscript", "svg"]):
            tag.decompose()
        title = (soup.title.string or "").strip() if soup.title and soup.title.string else ""
        text = " ".join(soup.get_text(" ", strip=True).split())
        safe_text, warnings = sanitize_untrusted_web_text(text[:max_chars])
        return {
            "ok": True,
            "url": cleaned,
            "title": title,
            "content": safe_text,
            "injection_warnings": warnings,
        }

    def browse_and_read_sync(self, url: str, *, max_chars: int = 4000) -> dict[str, Any]:
        """Render a JS-heavy webpage using installed Playwright Chromium on G: and extract text."""
        cleaned = url.strip()
        if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
            return {"ok": False, "message": "Only http:// and https:// URLs are allowed."}

        self._guard.authorize_or_raise(
            ActionRequest(
                domain="browser",
                action="browse_and_read",
                description=f"Open and render page in headless Chromium: {cleaned}",
                risk=RiskLevel.MEDIUM,
                metadata={"url": cleaned},
            )
        )

        async def _run() -> dict[str, Any]:
            from playwright.async_api import async_playwright

            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                try:
                    page = await browser.new_page()
                    await page.goto(cleaned, wait_until="domcontentloaded", timeout=20000)
                    title = await page.title()
                    body_text = await page.inner_text("body")
                    clean_text = " ".join(body_text.split())[:max_chars]
                    safe_text, warnings = sanitize_untrusted_web_text(clean_text)
                    return {
                        "ok": True,
                        "url": page.url,
                        "title": title,
                        "content": safe_text,
                        "injection_warnings": warnings,
                    }
                finally:
                    await browser.close()

        try:
            return asyncio.run(_run())
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "url": cleaned, "message": f"Playwright browser failed: {exc}"}
