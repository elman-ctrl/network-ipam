import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import app


class InventoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ, IPAM_DB=folder.name + "/test.db")
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.assertEqual(self.create("10.0.0.0/30").status_code, 201)

    def create(self, cidr, vlan=10):
        return self.client.post("/api/networks", json=dict(name="Lab", cidr=cidr, vlan=vlan))

    def allocate(self, ip=""):
        return self.client.post("/api/hosts", json=dict(net=1, name="Test", ip=ip))

    def test_overlap(self):
        self.assertEqual(self.create("10.0.0.0/24").status_code, 409)
        self.assertEqual(self.create("10.0.0.4/30").status_code, 201)

    def test_invalid(self):
        for cidr in ["10.0.0.1/24", "::/64", "10.0.0.4/31"]:
            self.assertEqual(self.create(cidr).status_code, 422)
        self.assertEqual(self.create("10.0.1.0/24", 4095).status_code, 422)

    def test_reserved(self):
        for ip in ["invalid", "10.0.0.0", "10.0.0.3", "10.0.0.5"]:
            self.assertEqual(self.allocate(ip).status_code, 422)

    def test_duplicate(self):
        self.assertEqual(self.allocate().json()["ip"], "10.0.0.1")
        self.assertEqual(self.allocate("10.0.0.1").status_code, 409)

    def test_protect(self):
        self.allocate()
        self.assertEqual(self.client.delete("/api/networks/1").status_code, 409)
        self.assertEqual(self.client.delete("/api/hosts/1").status_code, 200)
        self.assertEqual(self.client.delete("/api/networks/1").status_code, 200)
        self.assertEqual(self.allocate().status_code, 404)

    def test_concurrent_exhaustion(self):
        with ThreadPoolExecutor(6) as pool:
            results = list(pool.map(lambda _: self.allocate().status_code, range(6)))
        self.assertCountEqual(results, [201]*2 + [409]*4)
        hosts = self.client.get("/api/inventory").json()[0]["hosts"]
        self.assertEqual({h["ip"] for h in hosts}, {"10.0.0.1", "10.0.0.2"})

    def test_reuse(self):
        first = self.allocate().json()
        self.client.delete("/api/hosts/1")
        second = self.allocate().json()
        self.assertEqual(first["ip"], second["ip"])
        self.assertNotEqual(first["id"], second["id"])
