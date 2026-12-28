"""Browser automation contracts via Browser-Use."""

from app.automation.browser.interfaces import (
    BrowserAutomationAdapter,
    BrowserUseAdapter,
    sanitize_untrusted_web_text,
)
from app.automation.browser.local_browser import LocalWebTools

__all__ = ["BrowserAutomationAdapter", "BrowserUseAdapter", "LocalWebTools", "sanitize_untrusted_web_text"]
