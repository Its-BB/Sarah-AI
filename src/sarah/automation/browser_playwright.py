from __future__ import annotations

from datetime import datetime
import os
from pathlib import Path
import time
from typing import Any

class BrowserAutomation:
  def __init__(self) -> None:
    self._playwright = None
    self._browser = None
    self._context = None
    self._page = None
    self._current_browser_name = "chromium"
    self.debug_dir = Path("data/logs/browser")
    self.debug_dir.mkdir(parents=True, exist_ok=True)

  def _resolve_executable_path(self, browser: str) -> str | None:
    browser_key = browser.strip().lower()
    if browser_key == "opera_gx":
      candidate = Path(os.path.expandvars(r"%LOCALAPPDATA%\Programs\Opera GX\opera.exe"))
      if candidate.exists():
        return str(candidate)
    return None

  def _ensure_session(self, browser: str) -> None:
    if self._page is not None:
      return
    from playwright.sync_api import sync_playwright

    self._playwright = sync_playwright().start()
    executable_path = self._resolve_executable_path(browser)
    chromium = self._playwright.chromium
    launch_args: dict[str, Any] = {"headless": False}
    if executable_path is not None:
      launch_args["executable_path"] = executable_path
    self._browser = chromium.launch(**launch_args)
    self._context = self._browser.new_context()
    self._page = self._context.new_page()
    self._current_browser_name = browser

  def _capture_debug_artifacts(self, label: str) -> dict[str, str]:
    if self._page is None:
      return {}
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_label = "".join(ch if ch.isalnum() or ch in {"_", "-"} else "_" for ch in label)
    screenshot_path = self.debug_dir / f"{safe_label}_{timestamp}.png"
    html_path = self.debug_dir / f"{safe_label}_{timestamp}.html"
    try:
      self._page.screenshot(path=str(screenshot_path), full_page=True)
    except Exception:
      screenshot_path = Path("")
    try:
      html_path.write_text(self._page.content(), encoding="utf-8")
    except Exception:
      html_path = Path("")
    artifacts: dict[str, str] = {}
    if str(screenshot_path):
      artifacts["screenshot"] = str(screenshot_path)
    if str(html_path):
      artifacts["html_dump"] = str(html_path)
    return artifacts

  def _query_first(self, selectors: list[str]):
    if self._page is None:
      return None
    for selector in selectors:
      try:
        node = self._page.query_selector(selector)
      except Exception:
        node = None
      if node is not None:
        return node
    return None

  def check_browser_available(self, browser: str) -> bool:
    normalized = browser.strip().lower()
    if normalized in {"opera_gx", "chrome", "edge", "chromium"}:
      return True
    return False

  def open_url(self, browser: str, url: str) -> dict[str, str]:
    if not self.check_browser_available(browser):
      return {"status": "error", "message": "Browser is not available"}
    self._ensure_session(browser)
    assert self._page is not None
    self._page.goto(url, wait_until="domcontentloaded", timeout=30000)
    return {"status": "ok", "message": f"Opened {url} in {browser}"}

  def _login_instagram_if_needed(self) -> None:
    assert self._page is not None
    self._page.goto("https://www.instagram.com/", wait_until="domcontentloaded", timeout=30000)

    if "accounts/login" not in self._page.url and "instagram.com" in self._page.url:
      return

    username = os.getenv("INSTAGRAM_USERNAME", "")
    password = os.getenv("INSTAGRAM_PASSWORD", "")
    if not username or not password:
      raise RuntimeError(
        "Instagram credentials missing. Set INSTAGRAM_USERNAME and INSTAGRAM_PASSWORD."
      )

    username_node = self._query_first(
      [
        'input[name="username"]',
        'input[aria-label="Phone number, username, or email"]',
      ]
    )
    password_node = self._query_first(['input[name="password"]', 'input[aria-label="Password"]'])
    submit_node = self._query_first(['button[type="submit"]', 'button:has-text("Log in")'])
    if username_node is None or password_node is None or submit_node is None:
      artifacts = self._capture_debug_artifacts("instagram_login_selectors_missing")
      raise RuntimeError(
        "Instagram login selectors not found."
        + (f" Debug: {artifacts}" if artifacts else "")
      )

    username_node.fill(username)
    password_node.fill(password)
    submit_node.click()
    self._page.wait_for_url("**/instagram.com/**", timeout=45000)

  def send_instagram_message(self, target: str, message: str, browser: str = "chromium") -> dict[str, str]:
    if not target:
      return {"status": "error", "message": "No Instagram target available"}
    self._ensure_session(browser)
    assert self._page is not None

    try:
      self._login_instagram_if_needed()
      self._page.goto("https://www.instagram.com/direct/inbox/", timeout=45000)
    except Exception as error:
      artifacts = self._capture_debug_artifacts("instagram_open_inbox_failed")
      return {
        "status": "error",
        "message": (
          f"Failed to open Instagram inbox: {error}."
          + (f" Debug: {artifacts}" if artifacts else "")
        ),
      }

    # Let inbox hydrate before querying dynamic selectors.
    time.sleep(2)
    clicked_thread = False
    if target != "first_person":
      search_selectors = [
        'input[placeholder*="Search"]',
        'input[aria-label*="Search"]',
        'input[placeholder*="search"]',
      ]
      for selector in search_selectors:
        search_box = self._query_first([selector])
        if search_box is not None:
          search_box.click()
          search_box.fill(target)
          time.sleep(1.2)
          result = self._query_first(
            [
              'a[href^="/direct/t/"]',
              'div[role="link"][href^="/direct/t/"]',
              'div[role="button"]',
            ]
          )
          if result is not None:
            result.click()
            clicked_thread = True
            break
    if not clicked_thread:
      candidates = [
        'a[href^="/direct/t/"]',
        'div[role="link"][href^="/direct/t/"]',
        'div[role="listitem"] a[href^="/direct/t/"]',
        'div[role="button"]',
      ]
      for selector in candidates:
        try:
          elements = self._page.query_selector_all(selector)
        except Exception:
          elements = []
        if elements:
          elements[0].click()
          clicked_thread = True
          break
    if not clicked_thread:
      artifacts = self._capture_debug_artifacts("instagram_thread_not_found")
      return {
        "status": "error",
        "message": (
          "Could not find a message thread in Instagram inbox."
          + (f" Debug: {artifacts}" if artifacts else "")
        ),
      }

    input_selectors = [
      'div[contenteditable="true"][role="textbox"]',
      'textarea[placeholder*="Message"]',
    ]
    textbox = None
    for selector in input_selectors:
      textbox = self._query_first([selector])
      if textbox is not None:
        break
    if textbox is None:
      artifacts = self._capture_debug_artifacts("instagram_textbox_not_found")
      return {
        "status": "error",
        "message": (
          "Could not find Instagram message input box."
          + (f" Debug: {artifacts}" if artifacts else "")
        ),
      }

    textbox.click()
    textbox.fill(message)
    self._page.keyboard.press("Enter")
    if message and target:
      return {"status": "ok", "message": f"Sent Instagram message to {target}"}
    artifacts = self._capture_debug_artifacts("instagram_send_verification_failed")
    return {
      "status": "error",
      "message": "Message send verification failed."
      + (f" Debug: {artifacts}" if artifacts else ""),
    }
