from __future__ import annotations

import os
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


ROOT = Path(__file__).resolve().parents[1]
SCREENSHOT_DIR = ROOT / "screenshots"
SCREENSHOT_DIR.mkdir(exist_ok=True)


def click_page(driver, page: str) -> None:
    button = driver.find_element(By.CSS_SELECTOR, f".nav-item[data-page='{page}']")
    driver.execute_script("arguments[0].click();", button)
    time.sleep(1.4)


def capture(driver, name: str, description: str) -> None:
    path = SCREENSHOT_DIR / f"{name}.png"
    time.sleep(1.2)
    driver.save_screenshot(str(path))
    print(f"Captured: {name} - {description}")


def capture_all_screenshots(base_url: str = "http://localhost:8000") -> None:
    """Automatically capture professional screenshots."""
    options = Options()
    options.add_argument("--window-size=1440,1100")
    options.add_argument("--disable-gpu")
    if os.getenv("CALDER_HEADLESS_SCREENSHOTS", "true").lower() in {"1", "true", "yes"}:
        options.add_argument("--headless=new")

    driver = webdriver.Chrome(options=options)
    wait = WebDriverWait(driver, 15)
    try:
        # Load app, set theme to blue in localStorage, then reload to apply
        driver.get(base_url)
        try:
            driver.execute_script("window.localStorage.setItem('calder-enterprise-theme','blue');")
            driver.refresh()
        except Exception:
            # Fallback: some Chrome setups restrict localStorage access immediately; ignore and continue
            pass
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".app-header")))
        capture(driver, "01_dashboard_main", "Main dashboard view")

        click_page(driver, "classifier")
        editor = driver.find_element(By.ID, "ticketEditor")
        driver.execute_script("arguments[0].innerText = 'Your app crashed 5 times today. Fix it!'; arguments[0].dispatchEvent(new Event('input', { bubbles: true }));", editor)
        capture(driver, "02_classifier_input", "Classifier with input text")

        driver.find_element(By.ID, "classifyButton").click()
        time.sleep(2)
        capture(driver, "03_classification_result", "Classification animation result")

        click_page(driver, "analytics")
        capture(driver, "04_analytics_charts", "Analytics dashboard with charts")

        click_page(driver, "history")
        capture(driver, "05_ticket_history", "Ticket history card view")

        click_page(driver, "settings")
        capture(driver, "06_settings_panel", "Settings configuration")

        driver.find_element(By.ID, "themeToggle").click()
        time.sleep(1)
        click_page(driver, "dashboard")
        capture(driver, "07_dark_mode", "Dark theme enabled")

        driver.set_window_size(390, 900)
        time.sleep(1)
        capture(driver, "08_mobile_view", "Mobile responsive view")

        driver.set_window_size(1440, 1100)
        click_page(driver, "classifier")
        capture(driver, "09_bulk_upload", "CSV bulk upload interface")

        driver.find_element(By.ID, "classifyButton").click()
        time.sleep(2)
        capture(driver, "10_response_preview", "Typewriter response effect")
    finally:
        driver.quit()


if __name__ == "__main__":
    capture_all_screenshots()
