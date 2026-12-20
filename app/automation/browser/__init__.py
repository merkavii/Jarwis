"""Browser automation contracts via Browser-Use."""

from app.automation.browser.interfaces import (
    BrowserAutomationAdapter,
    BrowserUseAdapter,
    sanitize_untrusted_web_text,
)

__all__ = ["BrowserAutomationAdapter", "BrowserUseAdapter", "sanitize_untrusted_web_text"]
