"""End-to-end check: Selenium opens Swagger UI (/docs) and clicks through the whole claim flow.

Start the API first (uvicorn app.main:app), then in another terminal:
    python -m scripts.e2e_swagger            # watch it in Chrome
    python -m scripts.e2e_swagger --headless # run without a window

It uses the real LLM (your .env), so it makes a few Groq calls.
Screenshots of every step go to data/results/e2e/.
"""
import argparse
import json
import sys
import time
from pathlib import Path

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

PASSWORD = "claimassist-demo"
CLAIM_TEXT = ("On 20 December 2026 another driver hit my parked car on Breestraat in Leiden. "
              "The rear bumper is dented and the left tail light is broken. Nobody was hurt. "
              "I didn't see the driver, so I reported it to the police: report number 2026-LEI-4471.")
# Find an endpoint's block by its method and path text (works across Swagger UI versions).
FIND_BLOCK_JS = """
const [method, path] = arguments;
for (const block of document.querySelectorAll('.opblock')) {
  const m = block.querySelector('.opblock-summary-method');
  const p = block.querySelector('.opblock-summary-path');
  if (!m || !p) continue;
  const text = p.textContent.replace(/[\\s\\u200b]/g, '');
  if (m.textContent.trim().toUpperCase() === method && text === path) return block;
}
return null;
"""
SHOTS = Path(__file__).resolve().parents[2] / "data" / "results" / "e2e"


class Swagger:
    def __init__(self, base_url: str, headless: bool, pause: float):
        options = webdriver.ChromeOptions()
        if headless:
            options.add_argument("--headless=new")
        options.add_argument("--window-size=1400,1000")
        self.driver = webdriver.Chrome(options=options)  # Selenium Manager fetches the driver
        self.wait = WebDriverWait(self.driver, 60)
        self.pause = pause
        self.results: list[tuple[str, bool, str]] = []
        self.step = 0
        SHOTS.mkdir(parents=True, exist_ok=True)
        self.driver.get(f"{base_url}/docs")
        self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".opblock")))

    # ---------- small helpers ----------
    def click(self, element):
        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
        time.sleep(0.2)
        self.driver.execute_script("arguments[0].click();", element)
        time.sleep(self.pause)

    def type_into(self, element, text: str):
        # Swagger UI saves typed values after a short delay or on blur, so select all,
        # type, then Tab out and wait before pressing Execute.
        element.send_keys(Keys.CONTROL, "a")
        element.send_keys(Keys.DELETE)
        element.send_keys(text)
        element.send_keys(Keys.TAB)
        time.sleep(0.5)

    def find(self, css: str, root=None):
        root = root or self.driver
        return WebDriverWait(root, 30).until(lambda r: r.find_element(By.CSS_SELECTOR, css))

    # ---------- sign in / out ----------
    def _open_auth_modal(self):
        self.click(self.find("button.btn.authorize"))
        return self.find(".modal-ux")

    def login(self, email: str):
        modal = self._open_auth_modal()
        logout = [b for b in modal.find_elements(By.CSS_SELECTOR, ".auth-btn-wrapper button")
                  if b.text.strip() == "Logout"]
        if logout:
            self.click(logout[0])
        self.type_into(self.find("#oauth_username", modal), email)
        self.type_into(self.find("#oauth_password", modal), PASSWORD)
        self.click(self.find(".auth-btn-wrapper .authorize", modal))
        WebDriverWait(self.driver, 30).until(lambda d: any(
            b.text.strip() == "Logout" for b in modal.find_elements(By.CSS_SELECTOR, ".auth-btn-wrapper button")))
        self.click(self.find("button.close-modal", modal))
        print(f"   signed in as {email}")

    def logout(self):
        modal = self._open_auth_modal()
        for b in modal.find_elements(By.CSS_SELECTOR, ".auth-btn-wrapper button"):
            if b.text.strip() == "Logout":
                self.click(b)
                break
        self.click(self.find("button.close-modal", modal))
        print("   signed out")

    # ---------- run one endpoint ----------
    def call(self, method: str, path: str, params: dict | None = None, body: dict | None = None):
        block = self.wait.until(lambda d: d.execute_script(FIND_BLOCK_JS, method.upper(), path))
        if "is-open" not in block.get_attribute("class"):
            self.click(block.find_element(By.CSS_SELECTOR, "button.opblock-summary-control"))
        try_out = block.find_elements(By.CSS_SELECTOR, "button.try-out__btn")
        if try_out and try_out[0].text.strip().startswith("Try it out"):
            self.click(try_out[0])
        for name, value in (params or {}).items():
            self.type_into(self.find(f"input[placeholder='{name}']", block), str(value))
        if body is not None:
            self.type_into(self.find("textarea.body-param__text", block), json.dumps(body))
        old = block.find_elements(By.CSS_SELECTOR, ".live-responses-table")
        if old:  # clear the previous response so we read the new one
            for b in block.find_elements(By.CSS_SELECTOR, "button.btn-clear"):
                self.click(b)
        self.click(self.find("button.execute", block))
        status_cell = WebDriverWait(block, 90).until(lambda b: b.find_element(
            By.CSS_SELECTOR, ".live-responses-table tbody .response-col_status"))
        code = int(status_cell.text.strip().split()[0])
        text = block.find_element(By.CSS_SELECTOR, ".live-responses-table tbody .response-col_description pre.microlight").text
        try:
            data = json.loads(text)
        except ValueError:
            data = text
        return code, data

    def check(self, name: str, expected: int, method: str, path: str, **kwargs):
        code, data = self.call(method, path, **kwargs)
        ok = code == expected
        self.step += 1
        self.driver.save_screenshot(str(SHOTS / f"{self.step:02d}-{'ok' if ok else 'FAIL'}.png"))
        self.results.append((name, ok, f"{method} {path} -> {code} (expected {expected})"))
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {code}")
        return data


def run(sw: Swagger):
    sw.check("API is up", 200, "GET", "/health")
    sw.check("Not signed in: can't list claims", 401, "GET", "/claims")

    print("\n-- Policyholder files a claim --")
    sw.login("policyholder@claimassist.test")
    claim = sw.check("Create claim (AI extraction)", 201, "POST", "/claims", body={"text": CLAIM_TEXT})
    claim_id = claim["id"]
    print(f"   claim {claim_id}, AI found: {claim['extracted']}, missing: {claim['missing_fields']}")
    if claim["missing_fields"]:
        sw.check("Fill in what the AI missed", 200, "PUT", "/claims/{claim_id}", params={"claim_id": claim_id},
                 body={"claim_type": "motor", "incident_date": "2026-12-20", "location": "Breestraat, Leiden",
                       "damage_description": "Dented rear bumper, broken tail light", "injuries": "no",
                       "report_reference": "2026-LEI-4471"})
    sw.check("Submit claim", 200, "POST", "/claims/{claim_id}/submit", params={"claim_id": claim_id})

    print("\n-- Handler reviews it --")
    sw.login("handler@claimassist.test")
    sw.check("Handler can't file claims (role check)", 403, "POST", "/claims", body={"text": CLAIM_TEXT})
    queue = sw.check("Claims queue", 200, "GET", "/handler/claims")
    mine = [c for c in queue if c["id"] == claim_id]
    sw.results.append(("Claim is in the queue with an AI summary", bool(mine and mine[0]["ai_summary"]), ""))
    print(f"   AI summary: {mine[0]['ai_summary'] if mine else '-'}")
    sw.check("Start review", 200, "POST", "/handler/claims/{claim_id}/review", params={"claim_id": claim_id})
    sw.check("Reject without a reason is refused", 422, "POST", "/handler/claims/{claim_id}/decision",
             params={"claim_id": claim_id}, body={"action": "reject"})
    sw.check("Ask for more information", 200, "POST", "/handler/claims/{claim_id}/decision",
             params={"claim_id": claim_id},
             body={"action": "request_info", "reason": "Please add the exact address."})
    sw.check("Handler can't read the audit log", 403, "GET", "/admin/audit-log")

    print("\n-- Policyholder answers and resubmits --")
    sw.login("policyholder@claimassist.test")
    seen = sw.check("Policyholder sees the request", 200, "GET", "/claims/{claim_id}", params={"claim_id": claim_id})
    print(f"   status: {seen['status']}, reason: {(seen.get('latest_decision') or {}).get('reason')}")
    sw.check("Update location", 200, "PUT", "/claims/{claim_id}", params={"claim_id": claim_id},
             body={"location": "Breestraat 12, Leiden"})
    sw.check("Submit again", 200, "POST", "/claims/{claim_id}/submit", params={"claim_id": claim_id})

    print("\n-- Handler approves --")
    sw.login("handler@claimassist.test")
    sw.check("Approve", 200, "POST", "/handler/claims/{claim_id}/decision",
             params={"claim_id": claim_id}, body={"action": "approve"})
    sw.check("No second decision after approval", 409, "POST", "/handler/claims/{claim_id}/decision",
             params={"claim_id": claim_id}, body={"action": "reject", "reason": "Changed my mind"})

    print("\n-- Admin checks the audit log --")
    sw.login("admin@claimassist.test")
    log = sw.check("Audit log for this claim", 200, "GET", "/admin/audit-log", params={"claim_id": claim_id})
    events = [e["event_type"] for e in log] if isinstance(log, list) else []
    print("   events: " + " -> ".join(events))
    sw.results.append(("Audit log has the AI steps and the decision",
                       {"ai_extraction", "ai_summary", "handler_decision"} <= set(events), ""))
    sw.logout()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--pause", type=float, default=0.6, help="seconds to wait after each click")
    args = parser.parse_args()

    sw = Swagger(args.url, args.headless, args.pause)
    try:
        run(sw)
    except (TimeoutException, KeyError, TypeError) as error:
        sw.driver.save_screenshot(str(SHOTS / "error.png"))
        sw.results.append(("Run stopped early", False, repr(error)))
        print(f"\nStopped: {error!r} (screenshot: data/results/e2e/error.png)")
    finally:
        time.sleep(2)
        sw.driver.quit()

    passed = sum(ok for _, ok, _ in sw.results)
    print(f"\n{passed}/{len(sw.results)} checks passed")
    for name, ok, info in sw.results:
        if not ok:
            print(f"  FAIL {name} {info}")
    sys.exit(0 if passed == len(sw.results) else 1)


if __name__ == "__main__":
    main()
