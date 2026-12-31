"""Optional Atlas browser regressions using synthetic intercepted API responses.

Serve the local built frontend and set APP_URL/CHROMIUM_PATH as needed.
Run: python frontend/browser_refresh.py
"""
import asyncio
import os
import unittest
from playwright.async_api import async_playwright, expect

URL = os.getenv("APP_URL", "http://127.0.0.1:8173")
CHROMIUM_PATH = os.getenv("CHROMIUM_PATH", "/usr/bin/chromium")


def subnet(key, name, host):
    return {"id": key, "name": name, "cidr": f"192.0.2.{key * 4}/30",
            "vlan": key, "capacity": 2, "hosts": [{"id": key, "name": host,
                                                  "ip": f"192.0.2.{key * 4 + 1}"}]}


class RefreshTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.playwright = await async_playwright().start()
        self.addAsyncCleanup(self.playwright.stop)
        self.browser = await self.playwright.chromium.launch(
            executable_path=CHROMIUM_PATH, args=["--no-sandbox"])
        self.addAsyncCleanup(self.browser.close)
        self.page = await self.browser.new_page()
        self.errors = []
        self.page.on("pageerror", lambda err: self.errors.append(str(err)))
        self.pending = asyncio.Queue()
        self.initial = [subnet(1, "Initial subnet", "Initial host"),
                        subnet(2, "Second subnet", "Second host")]
        self.first = True

        async def handle(route):
            if self.first:
                self.first = False
                await route.fulfill(json=self.initial)
            else:
                await self.pending.put(route)

        await self.page.route("**/api/inventory", handle)
        await self.page.goto(URL)
        await expect(self.page.get_by_text("Initial host", exact=True)).to_be_visible()

    async def request(self):
        await self.page.get_by_role("button", name="Refresh").click()
        return await asyncio.wait_for(self.pending.get(), timeout=10)

    async def test_latest_response_cannot_be_overwritten(self):
        older = await self.request()
        newer = await self.request()
        await newer.fulfill(json=[subnet(2, "Newer subnet", "Newer host")])
        await expect(self.page.get_by_text("Newer host", exact=True)).to_be_visible()
        async with self.page.expect_response("**/api/inventory"):
            await older.fulfill(json=[subnet(1, "Stale subnet", "Stale host")])
        # Wait for the response and its rendering turn before inspecting state.
        await self.page.evaluate("new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        await expect(self.page.get_by_text("Newer host", exact=True)).to_be_visible(timeout=3000)
        await expect(self.page.get_by_text("Stale host", exact=True)).to_have_count(0)
        self.assertFalse(self.errors, self.errors)

    async def test_latest_success_suppresses_older_error(self):
        older = await self.request()
        newer = await self.request()
        await newer.fulfill(json=[subnet(2, "Newer subnet", "Newer host")])
        await expect(self.page.get_by_text("Newer host", exact=True)).to_be_visible()
        async with self.page.expect_response("**/api/inventory"):
            await older.fulfill(status=503, json={"error": "synthetic unavailable"})
        await self.page.evaluate("new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        await expect(self.page.get_by_role("alert")).to_have_count(0)
        self.assertFalse(self.errors, self.errors)

    async def test_removed_selected_subnet_returns_to_all_subnets(self):
        await self.page.get_by_label("Filter subnet").select_option("1")
        await expect(self.page.get_by_text("Second host", exact=True)).to_have_count(0)
        latest = await self.request()
        await latest.fulfill(json=[self.initial[1]])
        await expect(self.page.get_by_text("Second host", exact=True)).to_be_visible(timeout=3000)
        await expect(self.page.get_by_label("Filter subnet")).to_have_value("0")
        self.assertFalse(self.errors, self.errors)


if __name__ == "__main__":
    unittest.main(verbosity=2)
