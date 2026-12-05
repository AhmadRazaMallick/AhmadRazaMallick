"""HTTP regression tests. Uses the same Java source launcher as a normal user."""
import concurrent.futures
import json
import re
import subprocess
import tempfile
import unittest
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

PROJECT = Path(__file__).resolve().parents[1]
SAMPLE = dict(name="Demo Subscriber", phone="0000000123", month="2022-09", plan="starter", minutes="145")


class BillingTests(unittest.TestCase):
    def setUp(self):
        self.files = tempfile.TemporaryDirectory()
        self.addCleanup(self.files.cleanup)
        self.start_server()
        self.addCleanup(self.stop_server)

    def start_server(self):
        self.process = subprocess.Popen(
            ["java", "BillingServer.java", "0", self.files.name], cwd=PROJECT,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
        )
        for line in self.process.stdout:
            match = re.search(r"http://127\.0\.0\.1:\d+", line)
            if match:
                self.url = match.group()
                return
        self.process.wait()
        self.process.stdout.close()
        self.fail("The Java server did not start. Run java BillingServer.java in the project directory.")

    def stop_server(self):
        self.process.terminate()
        try:
            self.process.wait(timeout=6)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.process.stdout.close()

    def call(self, path, payload=None):
        data = urlencode(payload).encode() if payload is not None else None
        request = Request(self.url + path, data=data, headers={"X-Billing-Client": "Linebook"})
        try:
            response = urlopen(request, timeout=6)
        except HTTPError as error:
            response = error
        with response:
            return response.status, json.load(response)

    def test_worked_example_and_estimate_is_read_only(self):
        status, bill = self.call("/api/estimate", SAMPLE)
        self.assertEqual(status, 200)
        self.assertEqual([bill[k] for k in ("extraMinutes", "usage", "subtotal", "tax", "total")],
                         [45, 3375, 23275, 4190, 27465])
        self.assertEqual(self.call("/api/bills"), (200, []))

    def test_plan_allowances_and_rounding(self):
        _, catalog = self.call("/api/plans")
        self.assertEqual({p["code"] for p in catalog["plans"]}, {"starter", "plus", "max"})
        # Independent expected catalogue in integer paise.
        for code, base, included, rate in (("starter",19900,100,75), ("plus",34900,300,60), ("max",59900,650,45)):
            for minutes in (0, included - 1, included, included + 1, 100000):
                with self.subTest(plan=code, minutes=minutes):
                    sub = base + max(0, minutes - included) * rate
                    tax = (Decimal(sub) * Decimal("0.18")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
                    status, bill = self.call("/api/estimate", dict(SAMPLE, plan=code, minutes=minutes))
                    self.assertEqual(status, 200)
                    self.assertEqual(bill["total"], sub + int(tax))

    def test_invalid_inputs_leave_no_bill(self):
        for key, value in (("minutes","-1"), ("minutes","1.5"), ("minutes","100001"),
                           ("phone","123"), ("month","2022-13"), ("month","0000-04"),
                           ("name","   "), ("plan","unknown")):
            with self.subTest(key=key, value=value):
                self.assertEqual(self.call("/api/bills", dict(SAMPLE, **{key:value}))[0], 400)
        self.assertEqual(self.call("/api/bills"), (200, []))

    def test_reopen_after_restart_and_separate_months(self):
        user = dict(SAMPLE, name='Asha D’Souza')
        status, initial = self.call("/api/bills", user)
        self.assertEqual(status, 201)
        self.assertEqual(self.call("/api/bills", dict(user, minutes=670))[0], 409)
        self.assertEqual(self.call("/api/bills", dict(user, month="2022-10"))[0], 201)
        self.stop_server()
        self.start_server()
        self.assertEqual(self.call("/api/bills/" + initial["id"]), (200, initial))
        self.assertEqual([b["month"] for b in self.call("/api/bills")[1]], ["2022-10", "2022-09"])

    def test_concurrent_saves_make_one_statement(self):
        def save(_):
            return self.call("/api/bills", SAMPLE)[0]
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as workers:
            statuses = list(workers.map(save, range(4)))
        self.assertCountEqual(statuses, [201, 409, 409, 409])
        self.assertEqual(len(self.call("/api/bills")[1]), 1)

    def test_distinct_subscribers_and_missing_statement(self):
        self.assertEqual(self.call("/api/bills", SAMPLE)[0], 201)
        self.assertEqual(self.call("/api/bills", dict(SAMPLE, phone="0000000124"))[0], 201)
        self.assertEqual(len(self.call("/api/bills")[1]), 2)
        status, _ = self.call("/api/bills/11111111-1111-1111-1111-111111111111")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
