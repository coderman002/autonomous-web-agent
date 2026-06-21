import logging
from pathlib import Path
from typing import Any, Dict
from playwright.sync_api import sync_playwright

import config

logger = logging.getLogger("BrowserController")

class BrowserController:
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.elements: Dict[str, Any] = {}
        self.screenshot_counter = 0

    def start(self) -> None:
        """Start Playwright browser and open a new page."""
        logger.info("Starting Playwright browser...")
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(
            headless=config.HEADLESS,
            args=["--no-sandbox", "--disable-setuid-sandbox"]
        )
        self.context = self.browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        self.context.set_default_timeout(config.PLAYWRIGHT_TIMEOUT)
        self.page = self.context.new_page()
        self.screenshot_counter = 0
        self.elements = {}

    def navigate_to(self, url: str) -> str:
        """Navigate to a target URL."""
        if not url.startswith("http://") and not url.startswith("https://"):
            url = "https://" + url
        logger.info(f"Navigating to: {url}")
        self.page.goto(url)
        self.page.wait_for_load_state("domcontentloaded")
        return self.page.url

    def capture_screenshot(self) -> Path:
        """Capture page screenshot and save to config screenshots directory."""
        self.screenshot_counter += 1
        path = config.SCREENSHOTS_DIR / f"step_{self.screenshot_counter:02d}.png"
        logger.info(f"Capturing screenshot to: {path}")
        self.page.screenshot(path=str(path))
        return path

    def get_interactive_elements(self) -> str:
        """
        Scan page for interactive elements and compile a simplified text representation.
        Assigns temporary numeric keys to elements for LLM planning commands.
        """
        # Script to query DOM and extract relevant tag attributes and positions
        js_script = """
        () => {
            const results = [];
            const elements = document.querySelectorAll(
                'a, button, input, textarea, select, [role="button"], [onclick], [contenteditable="true"]'
            );
            
            elements.forEach((el, index) => {
                // Check if element is visible and has dimensions
                const rect = el.getBoundingClientRect();
                if (rect.width === 0 || rect.height === 0) return;
                
                const style = window.getComputedStyle(el);
                if (style.display === 'none' || style.visibility === 'hidden') return;
                
                // Get display text/label
                let text = el.innerText || el.placeholder || el.getAttribute('aria-label') || el.value || '';
                text = text.trim().replace(/\\s+/g, ' ').substring(0, 80);
                
                results.push({
                    tagName: el.tagName.toLowerCase(),
                    text: text,
                    type: el.getAttribute('type') || '',
                    id: el.id || '',
                    name: el.name || '',
                    role: el.getAttribute('role') || '',
                    rect: {
                        x: Math.round(rect.x),
                        y: Math.round(rect.y),
                        width: Math.round(rect.width),
                        height: Math.round(rect.height)
                    }
                });
            });
            return results;
        }
        """
        raw_elements = self.page.evaluate(js_script)
        
        self.elements = {}
        output_lines = []
        
        for idx, el in enumerate(raw_elements):
            tag = el["tagName"]
            text = el["text"]
            el_type = el["type"]
            role = el["role"]
            rect = el["rect"]
            
            # Formulate label details
            type_desc = f" ({el_type})" if el_type else ""
            role_desc = f" role={role}" if role else ""
            desc = f"'{text}'" if text else "[empty]"
            
            key = f"{idx + 1}"
            self.elements[key] = el
            
            output_lines.append(
                f"[{key}] <{tag}{type_desc}{role_desc}> {desc} at position (x={rect['x']}, y={rect['y']})"
            )
            
        if not output_lines:
            return "No visible interactive elements detected on the current view."
            
        return "\n".join(output_lines)

    def execute_action(self, action: str, target_key: str, value: str = "") -> str:
        """
        Execute actions (click, type, select, enter) on a target element matching the key index.
        """
        if target_key not in self.elements:
            return f"Error: Element index [{target_key}] is not valid or no longer in view."
            
        el = self.elements[target_key]
        rect = el["rect"]
        # Click by coordinate offsets to avoid element shielding/intercept blocks
        x = rect["x"] + rect["width"] // 2
        y = rect["y"] + rect["height"] // 2
        
        try:
            if action == "click":
                logger.info(f"Clicking element [{target_key}] at position ({x}, {y})")
                self.page.mouse.click(x, y)
                self.page.wait_for_timeout(1000)
                return f"Successfully clicked element [{target_key}]."
                
            elif action == "type":
                logger.info(f"Typing '{value}' into element [{target_key}]")
                # Click the element center first to focus
                self.page.mouse.click(x, y)
                self.page.wait_for_timeout(200)
                
                # Select all and delete before typing (clears default/pre-filled value)
                self.page.keyboard.down("Control")
                self.page.keyboard.press("a")
                self.page.keyboard.up("Control")
                self.page.keyboard.press("Backspace")
                
                self.page.keyboard.type(value)
                self.page.wait_for_timeout(500)
                return f"Successfully typed '{value}' into element [{target_key}]."
                
            elif action == "press_enter":
                logger.info("Pressing Enter key...")
                self.page.keyboard.press("Enter")
                self.page.wait_for_timeout(1000)
                return "Successfully pressed Enter."
                
            elif action == "scroll":
                direction = value.lower() if value else "down"
                logger.info(f"Scrolling page {direction}")
                if direction == "up":
                    self.page.evaluate("window.scrollBy(0, -600)")
                else:
                    self.page.evaluate("window.scrollBy(0, 600)")
                self.page.wait_for_timeout(500)
                return f"Successfully scrolled page {direction}."
                
            else:
                return f"Error: Unknown action type '{action}'."
                
        except Exception as e:
            logger.error(f"Failed to execute {action} on element [{target_key}]: {e}")
            return f"Error: Execution failed: {str(e)}"

    def close(self) -> None:
        """Close browser resources safely."""
        logger.info("Tearing down Playwright browser instances...")
        try:
            if self.page:
                self.page.close()
            if self.context:
                self.context.close()
            if self.browser:
                self.browser.close()
            if self.playwright:
                self.playwright.stop()
        except Exception as e:
            logger.error(f"Error during browser teardown: {e}")
        finally:
            self.page = None
            self.context = None
            self.browser = None
            self.playwright = None
