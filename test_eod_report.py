"""Offline mocked unit tests and sample preview generator for eod_report.py."""
from datetime import datetime
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eod_report  # noqa: E402


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload
        self.text = json.dumps(payload)
        self.content = self.text.encode("utf-8")

    def raise_for_status(self):
        if self.status_code >= 400:
            err = requests.HTTPError(f"{self.status_code} Error")
            err.response = self
            raise err

    def json(self):
        return self._payload


class FakeOAuth1Session:
    def __init__(self, key, client_secret=None, **kwargs):
        self.key = key

    def fetch_request_token(self, url):
        return {"oauth_token": "req_tok", "oauth_token_secret": "req_sec"}

    def fetch_access_token(self, url):
        return {"oauth_token": "acc_tok_" + self.key}


def _sample_dataset():
    """Realistic clearly-fictional sample MX Merchant API responses for 2026-11-19."""
    # Deliberately include fake PII in the mock API payload to prove our code strips it!
    payments_any = [
        # Day (2026-11-19 CST = 2026-11-19T06:00:00Z .. 2026-11-20T05:59:59Z)
        {
            "id": 1001, "created": "2026-11-19T15:10:00Z", "type": "Sale", "status": "Settled",
            "amount": "249.00", "source": "Recurring", "tenderType": "Card",
            "invoice": "INV-1001", "customerCode": "C-001",
            "customerName": "PII_SHOULD_NEVER_APPEAR_ALICE",
            "cardAccount": {"cardType": "Visa", "last4": "9876", "hasContract": True},
        },
        {
            "id": 1020, "created": "2026-11-19T14:55:00Z", "type": "Sale", "status": "Declined",
            "amount": "249.00", "source": "Recurring", "tenderType": "Card",
            "invoice": "INV-1001", "customerCode": "C-001",
        },
        {
            "id": 1002, "created": "2026-11-19T16:30:00Z", "type": "Sale", "status": "Approved",
            "amount": "199.00", "source": "Recurring", "tenderType": "Card",
            "invoice": "INV-1002", "customerCode": "C-002",
            "customerName": "PII_SHOULD_NEVER_APPEAR_BOB",
            "cardAccount": {"cardType": "MasterCard", "last4": "5432", "hasContract": True},
        },
        {
            "id": 1003, "created": "2026-11-19T17:45:00Z", "type": "Sale", "status": "Settled",
            "amount": "1250.00", "source": "Invoice", "tenderType": "Card",
            "invoice": "INV-1003", "customerCode": "C-003",
        },
        {
            "id": 1004, "created": "2026-11-19T19:05:00Z", "type": "Sale", "status": "Settled",
            "amount": "850.00", "source": "Terminal", "tenderType": "Card",
            "invoice": "INV-1004", "customerCode": "C-004",
        },
        {
            "id": 1005, "created": "2026-11-19T20:15:00Z", "type": "Sale", "status": "Settled",
            "amount": "325.00", "source": "QuickPay", "tenderType": "Card",
            "invoice": "INV-1005", "customerCode": "C-005",
        },
        {
            "id": 1006, "created": "2026-11-19T14:00:00Z", "type": "Sale", "status": "Declined",
            "amount": "249.00", "source": "Recurring", "tenderType": "Card",
            "invoice": "INV-1006", "customerCode": "C-006",
        },
        {
            "id": 1007, "created": "2026-11-19T14:05:00Z", "type": "Sale", "status": "Declined",
            "amount": "199.00", "source": "Recurring", "tenderType": "Card",
            "invoice": "INV-1007", "customerCode": "C-007",
        },
        {
            "id": 1008, "created": "2026-11-19T18:00:00Z", "type": "Sale", "status": "Declined",
            "amount": "450.00", "source": "QuickPay", "tenderType": "Card",
            "invoice": "INV-1008", "customerCode": "C-008",
        },
        # Earlier in Week (Sun 2026-11-15 .. Wed 2026-11-18)
        {
            "id": 1009, "created": "2026-11-17T15:00:00Z", "type": "Sale", "status": "Settled",
            "amount": "6400.00", "source": "Recurring", "tenderType": "Card",
            "invoice": "INV-1009", "customerCode": "C-009",
        },
        {
            "id": 1010, "created": "2026-11-17T17:00:00Z", "type": "Sale", "status": "Settled",
            "amount": "3100.00", "source": "Invoice", "tenderType": "Card",
            "invoice": "INV-1010", "customerCode": "C-010",
        },
        {
            "id": 1011, "created": "2026-11-16T18:00:00Z", "type": "Sale", "status": "Settled",
            "amount": "1950.00", "source": "Terminal", "tenderType": "Card",
            "invoice": "INV-1011", "customerCode": "C-011",
        },
        {
            "id": 1012, "created": "2026-11-16T15:00:00Z", "type": "Sale", "status": "Declined",
            "amount": "249.00", "source": "Recurring", "tenderType": "Card",
            "invoice": "INV-1012", "customerCode": "C-012",
        },
        {
            "id": 1013, "created": "2026-11-18T16:00:00Z", "type": "Refund", "status": "Settled",
            "amount": "-150.00", "source": "QuickPay", "tenderType": "Card",
            "invoice": "INV-1013", "customerCode": "C-013",
        },
        # Earlier in Month (2026-11-01 .. 2026-11-14)
        {
            "id": 1014, "created": "2026-11-05T16:00:00Z", "type": "Sale", "status": "Settled",
            "amount": "28400.00", "source": "Recurring", "tenderType": "Card",
            "invoice": "INV-1014", "customerCode": "C-014",
        },
        {
            "id": 1015, "created": "2026-11-08T18:00:00Z", "type": "Sale", "status": "Settled",
            "amount": "9800.00", "source": "Invoice", "tenderType": "Card",
            "invoice": "INV-1015", "customerCode": "C-015",
        },
        {
            "id": 1016, "created": "2026-11-10T18:00:00Z", "type": "Sale", "status": "Settled",
            "amount": "4200.00", "source": "Link2Pay", "tenderType": "Card",
            "invoice": "INV-1016", "customerCode": "C-016",
        },
        {
            "id": 1017, "created": "2026-11-12T15:00:00Z", "type": "Sale", "status": "Declined",
            "amount": "598.00", "source": "Recurring", "tenderType": "Card",
            "invoice": "INV-1017", "customerCode": "C-017",
        },
        {
            "id": 1018, "created": "2026-11-11T19:00:00Z", "type": "Return", "status": "Settled",
            "amount": "-299.00", "source": "Invoice", "tenderType": "Card",
            "invoice": "INV-1018", "customerCode": "C-018",
        },
    ]

    payments_cash = [
        {
            "id": 1099, "created": "2026-11-19T18:30:00Z", "type": "Sale", "status": "Settled",
            "amount": "150.00", "source": "QuickPay", "tenderType": "Cash",
            "invoice": "INV-1099", "customerCode": "C-099",
        },
    ]

    batches = [
        {
            "id": 5007, "reference": "0198", "status": "Closed",
            "closed": "2026-11-20T01:30:00Z",  # 2026-11-19 19:30 CST
            "saleCount": 5, "saleAmount": "2873.00",
            "returnCount": 0, "returnAmount": "0.00",
            "netCount": 5, "netAmount": "2873.00",
            "tenderType": "Card", "device": "Z11X",
        },
        {
            "id": 5006, "reference": "0197", "status": "Closed",
            "closed": "2026-11-19T02:00:00Z",  # 2026-11-18 20:00 CST
            "saleCount": 4, "saleAmount": "1450.00",
            "returnCount": 1, "returnAmount": "150.00",
            "netCount": 5, "netAmount": "1300.00",
            "tenderType": "Card", "device": "Z11X",
        },
        {
            "id": 5005, "reference": "0196", "status": "Closed",
            "closed": "2026-11-18T02:00:00Z",  # 2026-11-17 20:00 CST
            "saleCount": 18, "saleAmount": "9500.00",
            "returnCount": 0, "returnAmount": "0.00",
            "netCount": 18, "netAmount": "9500.00",
            "tenderType": "Card", "device": "Z11X",
        },
        {
            "id": 5004, "reference": "0195", "status": "Closed",
            "closed": "2026-11-17T02:00:00Z",  # 2026-11-16 20:00 CST (will be matched)
            "saleCount": 7, "saleAmount": "1950.00",
            "returnCount": 0, "returnAmount": "0.00",
            "netCount": 7, "netAmount": "1950.00",
            "tenderType": "Card", "device": "Z11X",
        },
        {
            "id": 5003, "reference": "0194", "status": "Closed",
            "closed": "2026-11-16T02:00:00Z",  # 2026-11-15 20:00 CST (intentionally unmatched -> flagged!)
            "saleCount": 3, "saleAmount": "745.00",
            "returnCount": 0, "returnAmount": "0.00",
            "netCount": 3, "netAmount": "745.00",
            "tenderType": "Card", "device": "Z11X",
        },
        {
            "id": 5002, "reference": "0193", "status": "Closed",
            "closed": "2026-11-15T01:00:00Z",  # 2026-11-14 19:00 CST
            "saleCount": 2, "saleAmount": "300.00",
            "returnCount": 0, "returnAmount": "0.00",
            "netCount": 2, "netAmount": "300.00",
            "tenderType": "Cash", "device": "",
        },
    ]

    volume = [
        {"batchNumberId": 5007, "batchNumber": "0198", "clearingReference": "0198", "cubeDate": "2026-11-19T12:00:00Z", "totalAmount": "2873.00"},
        {"batchNumberId": 5006, "batchNumber": "0197", "clearingReference": "0197", "cubeDate": "2026-11-18T12:00:00Z", "totalAmount": "1300.00"},
        {"batchNumberId": 5005, "batchNumber": "0196", "clearingReference": "0196", "cubeDate": "2026-11-17T12:00:00Z", "totalAmount": "9500.00"},
        {"batchNumberId": 5004, "batchNumber": "0195", "clearingReference": "0195", "cubeDate": "2026-11-16T12:00:00Z", "totalAmount": "1950.00"},
    ]

    ach_items = [
        {
            "id": 9001, "workOfDate": "2026-11-16T12:00:00Z", "transmissionDate": "2026-11-17T12:00:00Z",
            "achCodeDescription": "DEPOSIT - CHECKING", "creditAmount": "1950.00", "debitAmount": "0.00", "netAmount": "1950.00",
            "routingNumberLast4": "0104", "accountNumberLast4": "0200",
        },
        {
            "id": 9002, "workOfDate": "2026-11-17T12:00:00Z", "transmissionDate": "2026-11-18T12:00:00Z",
            "achCodeDescription": "DEPOSIT - CHECKING", "creditAmount": "9500.00", "debitAmount": "0.00", "netAmount": "9500.00",
            "routingNumberLast4": "0104", "accountNumberLast4": "0200",
        },
        {
            "id": 9003, "workOfDate": "2026-11-18T12:00:00Z", "transmissionDate": "2026-11-19T12:00:00Z",
            "achCodeDescription": "DEPOSIT - CHECKING", "creditAmount": "1300.00", "debitAmount": "0.00", "netAmount": "1300.00",
            "routingNumberLast4": "0104", "accountNumberLast4": "0200",
        },
    ]

    expiring_cards = [
        {
            "accountVaultId": 701, "customerId": 801,
            "customerName": "PII_CARDHOLDER_SHOULD_NOT_APPEAR",
            "accountNumberLast4": "4321",
            "primaryContact": "555-0199",
            "expirationDate": "2026-11-30T00:00:00",
            "cardType": "Visa", "hasContract": True,
        },
        {
            "accountVaultId": 702, "customerId": 802,
            "customerName": "PII_CARDHOLDER_TWO",
            "accountNumberLast4": "8765",
            "primaryContact": "patient2@example.com",
            "expirationDate": "2026-12-15T00:00:00",
            "cardType": "Visa", "hasContract": True,
        },
        {
            "accountVaultId": 703, "customerId": 803,
            "customerName": "PII_CARDHOLDER_THREE",
            "accountNumberLast4": "1119",
            "primaryContact": "555-0144",
            "expirationDate": "2026-12-10T00:00:00",
            "cardType": "MasterCard", "hasContract": False,
        },
        {
            "accountVaultId": 704, "customerId": 804,
            "customerName": "PII_CARDHOLDER_FOUR",
            "accountNumberLast4": "2228",
            "primaryContact": "555-0155",
            "expirationDate": "2027-01-12T00:00:00",
            "cardType": "Amex", "hasContract": True,
        },
        {
            "accountVaultId": 705, "customerId": 805,
            "customerName": "PII_CARDHOLDER_FIVE",
            "accountNumberLast4": "3337",
            "primaryContact": "555-0166",
            "expirationDate": "2027-01-15T00:00:00",
            "cardType": "Discover", "hasContract": False,
        },
    ]

    contracts = [
        {
            "id": 1, "status": "Active", "interval": "Monthly", "every": 1, "on": 25,
            "startDate": "2026-01-25", "nextBillDate": "2026-11-25",
            "grandTotalAmount": "200.00", "amount": "200.00",
            "hasDeclinedPayment": False, "contractLastPaymentDate": "2026-10-25",
            "customerName": "PII_CONTRACT_CUSTOMER", "name": "PII_CONTRACT_NAME",
        },
        {
            "id": 2, "status": "Active", "interval": "Weekly", "every": 1,
            "startDate": "2026-11-06", "nextBillDate": "2026-11-20",
            "grandTotalAmount": "50.00", "amount": "50.00",
            "hasDeclinedPayment": True, "contractLastPaymentDate": "2026-11-13",
        },
        {
            "id": 3, "status": "Active", "interval": "Monthly", "every": 1, "on": 10,
            "startDate": "2026-01-10", "nextBillDate": "2026-12-10",
            "grandTotalAmount": "399.00", "amount": "399.00",
            "hasDeclinedPayment": False, "contractLastPaymentDate": "2026-09-10",
        },
        {
            "id": 4, "status": "Cancelled", "interval": "Monthly", "every": 1,
            "nextBillDate": "2026-11-21", "grandTotalAmount": "999.00",
            "customerName": "PII_CANCELLED_CUSTOMER",
        },
        {
            "id": 5, "status": "Active", "interval": "Monthly", "every": 1,
            "nextBillDate": "2027-01-15", "grandTotalAmount": "99.00", "amount": "99.00",
            "hasDeclinedPayment": False,
        },
        {
            "id": 6, "status": "Active", "interval": "custom-cycle", "every": 1,
            "nextBillDate": "2026-11-21", "grandTotalAmount": "75.00", "amount": "75.00",
            "hasDeclinedPayment": False, "contractLastPaymentDate": "2026-11-01",
        },
    ]

    return {
        "payments_any": payments_any,
        "payments_cash": payments_cash,
        "batches": batches,
        "volume": volume,
        "ach_items": ach_items,
        "expiring_cards": expiring_cards,
        "contracts": contracts,
    }


def _make_mock_get(data, *, contract_records=None, fail_endpoints=()):
    seen_payment_params = []

    def mock_get(url, params=None, headers=None, timeout=30):
        params = params or {}
        path = url.replace(eod_report.MXM, "")
        offset = int(params.get("offset", 0))
        limit = int(params.get("limit", 100))

        for bad in fail_endpoints:
            if path == bad:
                return FakeResponse(500 if bad != "contract" else 404, {"message": f"mock {bad} error"})

        if path == "payment":
            seen_payment_params.append(dict(params))
            rows = data["payments_cash"] if params.get("tenderType") == "Cash" else data["payments_any"]
            page = rows[offset:offset + limit]
            return FakeResponse(200, {"records": page, "recordCount": len(rows)})

        if path == "batch":
            page = data["batches"][offset:offset + limit]
            return FakeResponse(200, {"records": page, "recordCount": len(data["batches"])})

        if path == "report/volume":
            page = data["volume"][offset:offset + limit]
            return FakeResponse(200, {"records": page, "recordCount": len(data["volume"])})

        if path == "report/ach/items":
            page = data["ach_items"][offset:offset + limit]
            return FakeResponse(200, {"records": page, "recordCount": len(data["ach_items"])})

        if path == "report/cardexpiration":
            page = data["expiring_cards"][offset:offset + limit]
            return FakeResponse(200, {"records": page, "recordCount": len(data["expiring_cards"])})

        if path == "contract":
            recs = contract_records if contract_records is not None else data.get("contracts")
            if recs is None:
                return FakeResponse(404, {"message": "Not Found"})
            page = recs[offset:offset + limit]
            return FakeResponse(200, {"records": page, "recordCount": len(recs)})

        return FakeResponse(404, {"message": f"Unknown path {path}"})

    return mock_get, seen_payment_params


class TestEodReport(unittest.TestCase):
    def _base_cfg(self, multi=False):
        locs = [{
            "name": "Downtown",
            "merchantId": 999001,
            "consumerKey": "fake_key",
            "consumerSecret": "fake_secret",
        }]
        if multi:
            locs.append({
                "name": "Uptown",
                "merchantId": 999002,
                "consumerKey": "fake_key_2",
                "consumerSecret": "fake_secret_2",
            })
        return {
            "reportName": "End of Day Report",
            "brand": "Reports",
            "timezone": "America/Chicago",
            "locations": locs,
            "email": {
                "user": "sender@example.com",
                "password": "app-password",
                "sender": "Daily Reports <sender@example.com>",
                "recipients": ["owner@example.com"],
            },
        }

    def test_single_clinic_dashboard_and_privacy(self):
        data = _sample_dataset()
        mock_get, seen_params = _make_mock_get(data)
        with patch.object(eod_report, "OAuth1Session", FakeOAuth1Session), \
             patch.object(eod_report.requests, "get", side_effect=mock_get), \
             patch.object(eod_report.time, "sleep"):
            title, html_out = eod_report.build_report(
                self._base_cfg(multi=False), datetime(2026, 11, 19), watermark="SAMPLE DATA"
            )

        self.assertEqual(title, "End of Day Report for 2026-11-19")
        # Single-clinic hides All clinics KPI card and rows
        self.assertNotIn("All clinics", html_out)
        self.assertIn("Downtown", html_out)
        self.assertIn("Month net", html_out)
        self.assertIn("SAMPLE DATA", html_out)

        # includeCustomer=false was passed on all Get Payments calls
        self.assertTrue(len(seen_params) >= 2)
        for p in seen_params:
            self.assertEqual(p.get("includeCustomer"), "false")

        # Privacy check: zero PII leaked
        for forbidden in (
            "PII_SHOULD_NEVER_APPEAR_ALICE",
            "PII_SHOULD_NEVER_APPEAR_BOB",
            "PII_CARDHOLDER",
            "PII_CONTRACT_CUSTOMER",
            "PII_CONTRACT_NAME",
            "PII_CANCELLED_CUSTOMER",
            "9876", "5432", "4321", "8765", "1119", "2228", "3337",
            "555-0199", "patient2@example.com", "0104", "0200",
        ):
            self.assertNotIn(forbidden, html_out)

        # Core numbers: Day revenue = 249 + 199 + 1250 + 850 + 325 + 150(Cash) = 3,023.00
        self.assertIn("$3,023.00", html_out)
        # Day open declines = 249 + 199 + 450 = 898.00
        self.assertIn("$898.00", html_out)
        # Failed recurring Day open = 2 / $448.00; Week = 3 / $697.00; Month = 4 / $1,295.00
        self.assertIn("$448.00", html_out)
        self.assertIn("$697.00", html_out)
        self.assertIn("$1,295.00", html_out)
        self.assertIn("Recovered after retry", html_out)

        # Deposit matching is not attempted (Checkout v3 volume/ACH unusable).
        self.assertNotIn("⚠ No matching deposit", html_out)
        self.assertIn("Check bank", html_out)
        self.assertIn("Offline tender", html_out)
        self.assertIn("Deposit data is not available from the MX Checkout API", html_out)

        # Expiring cards: 3 in next 30d (2 with contracts), 5 in next 60d (3 with contracts)
        self.assertIn("2 linked to recurring contract(s)", html_out)
        self.assertIn("3 linked to recurring contract(s)", html_out)
        # Upcoming collections (Nov 20–30): $200 monthly + $50+$50 weekly + $75 first-only = $375.00
        self.assertIn("$375.00", html_out)
        self.assertIn("Upcoming Collections (Nov 20–Nov 30)", html_out)
        self.assertIn("Active with a Declined Payment", html_out)
        self.assertIn("Active but Behind on Payment", html_out)

    def test_multi_clinic_shows_all_clinics_and_pagination(self):
        # Create >100 payments to verify multi-page pagination works cleanly
        data = _sample_dataset()
        extra = [
            {
                "id": 2000 + i, "created": "2026-11-19T15:00:00Z", "type": "Sale", "status": "Settled",
                "amount": "10.00", "source": "Recurring", "tenderType": "Card",
                "invoice": f"EX-{i}", "customerCode": f"C-EX-{i}",
            }
            for i in range(120)
        ]
        data["payments_any"] = data["payments_any"] + extra
        mock_get, _ = _make_mock_get(data)
        with patch.object(eod_report, "OAuth1Session", FakeOAuth1Session), \
             patch.object(eod_report.requests, "get", side_effect=mock_get), \
             patch.object(eod_report.time, "sleep"):
            _, html_out = eod_report.build_report(self._base_cfg(multi=True), datetime(2026, 11, 19))

        self.assertIn("All clinics net", html_out)
        self.assertIn("All clinics", html_out)
        self.assertIn("Downtown", html_out)
        self.assertIn("Uptown", html_out)

    def test_contracts_projection_when_available_and_failsoft_sections(self):
        data = _sample_dataset()
        contracts = [
            {"id": 1, "status": "Active", "interval": "Monthly", "every": 1,
             "startDate": "2026-01-25", "nextBillDate": "2026-11-25",
             "amount": "200.00", "grandTotalAmount": "9999.00"},
            {"id": 2, "status": "Active", "interval": "Weekly", "every": 1,
             "startDate": "2026-11-06", "nextBillDate": "2026-11-20",
             "amount": "50.00", "grandTotalAmount": "9999.00"},
            {"id": 3, "status": "Paused", "interval": "Monthly", "every": 1,
             "nextBillDate": "2026-11-22", "amount": "999.00", "grandTotalAmount": "9999.00"},
        ]
        mock_get, _ = _make_mock_get(data, contract_records=contracts, fail_endpoints=("report/volume", "report/ach/items"))
        with patch.object(eod_report, "OAuth1Session", FakeOAuth1Session), \
             patch.object(eod_report.requests, "get", side_effect=mock_get), \
             patch.object(eod_report.time, "sleep"):
            _, html_out = eod_report.build_report(self._base_cfg(multi=False), datetime(2026, 11, 19))

        # Active contracts = 2 (Paused excluded)
        # Rest of month (Nov 20–30): Nov 25 ($200) + weekly Nov 20 and 27 ($100) = $300.00
        self.assertIn("$300.00", html_out)
        self.assertIn("Upcoming Collections (Nov 20–Nov 30)", html_out)
        self.assertIn("Check bank", html_out)
        self.assertNotIn("⚠ No matching deposit", html_out)

    def test_cli_dry_run_output_does_not_send_email(self):
        data = _sample_dataset()
        mock_get, _ = _make_mock_get(data)
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_path = os.path.join(tmpdir, "config.json")
            out_path = os.path.join(tmpdir, "out.html")
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump(self._base_cfg(multi=False), f)

            with patch.object(eod_report, "OAuth1Session", FakeOAuth1Session), \
                 patch.object(eod_report.requests, "get", side_effect=mock_get), \
                 patch.object(eod_report, "send") as mock_send, \
                 patch.object(sys, "argv", ["eod_report.py", "--config", cfg_path, "--date", "2026-11-19", "--dry-run", "--output", out_path]):
                eod_report.main()
                mock_send.assert_not_called()

            with open(out_path, "r", encoding="utf-8") as f:
                rendered = f.read()
            self.assertIn("Downtown", rendered)
            self.assertIn("Batch &amp; Deposit Reconciliation", rendered)


    def test_failed_recurring_dedupes_retries_and_matches_open_declines(self):
        txs = [
            {"status": "Declined", "source": "Recurring", "type": "Sale", "amount": 100.0,
             "invoice_key": "A", "party_key": "p1"},
            {"status": "Declined", "source": "Recurring", "type": "Sale", "amount": 100.0,
             "invoice_key": "A", "party_key": "p1"},
            {"status": "Declined", "source": "Recurring", "type": "Sale", "amount": 100.0,
             "invoice_key": "A", "party_key": "p1"},
            {"status": "Declined", "source": "Recurring", "type": "Sale", "amount": 50.0,
             "invoice_key": "B", "party_key": "p2"},
            {"status": "Approved", "source": "Recurring", "type": "Sale", "amount": 50.0,
             "invoice_key": "B", "party_key": "p2"},
            {"status": "Declined", "source": "Invoice", "type": "Sale", "amount": 80.0,
             "invoice_key": "C", "party_key": "p3"},
        ]
        kpi = eod_report.summarize(txs)
        fr = eod_report.summarize_failed_recurring(txs)
        # A is open ($100 once, not $300). B later approved. C is Invoice, not Recurring.
        self.assertEqual(kpi["Open Declines"], 180.0)
        self.assertEqual(fr["open_count"], 1)
        self.assertEqual(fr["open_amount"], 100.0)
        self.assertEqual(fr["count"], 1)
        self.assertEqual(fr["amount"], 100.0)
        self.assertEqual(fr["attempts"], 4)
        self.assertEqual(fr["attempts_amount"], 350.0)
        self.assertEqual(fr["unique_count"], 2)
        self.assertEqual(fr["unique_invoices"], 2)
        self.assertLessEqual(fr["open_amount"], kpi["Open Declines"])
        # Invoice B declined then approved: recovered 1 / $50
        self.assertEqual(fr["recovered_invoices"], 1)
        self.assertEqual(fr["recovered_attempts"], 1)
        self.assertEqual(fr["recovered_amount"], 50.0)

    def test_empty_ach_and_unavailable_settlement_does_not_flag_unmatched(self):
        data = _sample_dataset()
        data["ach_items"] = []
        mock_get, _ = _make_mock_get(data, fail_endpoints=("report/volume",))
        with patch.object(eod_report, "OAuth1Session", FakeOAuth1Session),              patch.object(eod_report.requests, "get", side_effect=mock_get),              patch.object(eod_report.time, "sleep"):
            _, html_out = eod_report.build_report(self._base_cfg(multi=False), datetime(2026, 11, 19))
        self.assertNotIn("⚠ No matching deposit", html_out)
        self.assertIn("Check bank", html_out)
        self.assertIn("Deposit data is not available from the MX Checkout API", html_out)

    def test_mxminv_device_is_offline_tender(self):
        self.assertTrue(eod_report._is_offline_batch({"tender_type": "Cash", "device": "MXMINV01"}))
        self.assertTrue(eod_report._is_offline_batch({"tender_type": "Card", "device": "MXMINV01"}))
        self.assertTrue(eod_report._is_offline_batch({"tender_type": "", "device": "MXMINV02"}))
        self.assertFalse(eod_report._is_offline_batch({"tender_type": "Card", "device": "MXMRCG01"}))


    def test_contract_expected_collections_mapping(self):
        from datetime import date
        start = date(2026, 11, 20)
        end7 = date(2026, 11, 26)
        end30 = date(2026, 12, 19)
        monthly = eod_report._sanitize_contract({
            "status": "Active", "interval": "Monthly", "every": 1,
            "nextBillDate": "2026-11-25", "amount": "200.00",
            "grandTotalAmount": "9999.00",  # merchant-wide constant; must be ignored
            "customerName": "MUST_BE_STRIPPED", "name": "ALSO_STRIPPED",
        })
        self.assertNotIn("customerName", monthly)
        self.assertNotIn("name", monthly)
        amt7, _ = eod_report._expected_collections(monthly, start, end7)
        amt30, _ = eod_report._expected_collections(monthly, start, end30)
        self.assertEqual(amt7, 200.0)
        self.assertEqual(amt30, 200.0)  # Dec 25 is after Dec 19

        weekly = eod_report._sanitize_contract({
            "status": "Active", "interval": "Weekly", "every": 1,
            "nextBillDate": "2026-11-20", "amount": "50.00",
        })
        amt7, _ = eod_report._expected_collections(weekly, start, end7)
        amt30, _ = eod_report._expected_collections(weekly, start, end30)
        self.assertEqual(amt7, 50.0)
        self.assertEqual(amt30, 250.0)  # 11/20, 11/27, 12/4, 12/11, 12/18

        unknown = eod_report._sanitize_contract({
            "status": "Active", "interval": "custom-cycle",
            "nextBillDate": "2026-11-21", "amount": "75.00",
            "grandTotalAmount": "9999.00",
        })
        amt7, fo7 = eod_report._expected_collections(unknown, start, end7)
        amt30, fo30 = eod_report._expected_collections(unknown, start, end30)
        self.assertEqual(amt7, 75.0)
        self.assertEqual(amt30, 75.0)
        self.assertTrue(fo7 and fo30)


class TestRefundRegression(unittest.TestCase):
    """Refunds billed in earlier months were reported as $0 when they had no
    top-level customerCode. includeCustomer=false strips customer.number, so
    money-out payments must be counted even without a customer link."""

    def _run(self, any_rows, refund_rows=None, fail_refund_pass=False):
        calls = []

        def mock_get(url, params=None, headers=None, timeout=30):
            params = dict(params or {})
            calls.append(params)
            offset = int(params.get("offset", 0))
            limit = int(params.get("limit", 100))
            if params.get("transactionType") == "Refund":
                if fail_refund_pass:
                    return FakeResponse(400, {})
                rows = refund_rows if refund_rows is not None else []
            elif params.get("tenderType") == "Cash":
                rows = []
            else:
                rows = any_rows
            return FakeResponse(200, {"records": rows[offset:offset + limit], "recordCount": len(rows)})

        windows = eod_report.report_windows(datetime(2026, 11, 24), eod_report.ZoneInfo("America/Chicago"))
        with patch.object(eod_report.requests, "get", side_effect=mock_get), \
             patch.object(eod_report.time, "sleep"):
            b = eod_report.fetch_payments_for_windows("tok", 1, windows)
        return {k: eod_report.summarize(v) for k, v in b.items()}, calls

    def _refunds(self, with_code):
        out = []
        for i, inv in enumerate(("INV-R1", "INV-R2", "INV-R3")):
            r = {"id": 9000 + i, "created": "2026-11-24T18:31:00Z", "type": "Refund",
                 "status": "Approved", "amount": "-125.00", "source": "QuickPay",
                 "tenderType": "Card", "invoice": inv}
            if with_code:
                r["customerCode"] = f"C-{i}"
            out.append(r)
        return out

    def _sale(self):
        return {"id": 100, "created": "2026-11-24T16:00:00Z", "type": "Sale", "status": "Settled",
                "amount": "500.00", "source": "Recurring", "tenderType": "Card",
                "invoice": "S1", "customerCode": "C-S"}

    def test_refund_without_customer_code_is_counted(self):
        sums, _ = self._run([self._sale()] + self._refunds(with_code=False))
        for period in ("Day", "Week to date", "Month to date"):
            self.assertAlmostEqual(sums[period]["Refund"], -375.00, places=2)
            self.assertAlmostEqual(sums[period]["Total"], 500.0 - 375.00, places=2)

    def test_refund_with_customer_code_still_counted_once(self):
        refunds = self._refunds(with_code=True)
        # appears in both the Any pass and the Refund-only pass -> must not double count
        sums, calls = self._run([self._sale()] + refunds, refund_rows=refunds)
        self.assertAlmostEqual(sums["Day"]["Refund"], -375.00, places=2)
        self.assertTrue(any(c.get("transactionType") == "Refund" for c in calls))
        for c in calls:
            self.assertEqual(c.get("includeCustomer"), "false")

    def test_refund_only_returned_by_refund_pass(self):
        sums, _ = self._run([self._sale()], refund_rows=self._refunds(with_code=False))
        self.assertAlmostEqual(sums["Day"]["Refund"], -375.00, places=2)

    def test_refund_pass_failure_does_not_break_report(self):
        sums, _ = self._run([self._sale()] + self._refunds(with_code=True), fail_refund_pass=True)
        self.assertAlmostEqual(sums["Day"]["Refund"], -375.00, places=2)

    def test_untied_sale_still_excluded(self):
        untied_sale = {"id": 55, "created": "2026-11-24T16:00:00Z", "type": "Sale",
                       "status": "Approved", "amount": "99.00", "source": "QuickPay",
                       "tenderType": "Card", "invoice": "X"}
        sums, _ = self._run([self._sale(), untied_sale])
        self.assertAlmostEqual(sums["Day"]["Sale"], 500.0, places=2)

    def test_refund_sharing_id_with_sale_does_not_overwrite(self):
        sale = self._sale()
        refund = {"id": 100, "created": "2026-11-24T18:31:00Z", "type": "Refund", "status": "Approved",
                  "amount": "-100.00", "source": "Priority", "tenderType": "Card", "invoice": "S1"}
        sums, _ = self._run([sale, refund])
        self.assertAlmostEqual(sums["Day"]["Sale"], 500.0, places=2)
        self.assertAlmostEqual(sums["Day"]["Refund"], -100.0, places=2)

    def test_positive_refund_amount_is_normalized_negative(self):
        r = self._refunds(with_code=True)
        for x in r:
            x["amount"] = "125.00"
        sums, _ = self._run(r)
        self.assertAlmostEqual(sums["Day"]["Refund"], -375.00, places=2)

    def test_declined_or_pending_refund_not_counted(self):
        r = self._refunds(with_code=False)
        r[0]["status"] = "Declined"
        sums, _ = self._run(r)
        self.assertAlmostEqual(sums["Day"]["Refund"], -250.00, places=2)


def generate_sample_preview(out_html_path):
    data = _sample_dataset()
    mock_get, _ = _make_mock_get(data)
    cfg = {
        "reportName": "End of Day Report",
        "brand": "Reports · Sample",
        "timezone": "America/Chicago",
        "locations": [{
            "name": "Downtown",
            "merchantId": 999001,
            "consumerKey": "sample_key",
            "consumerSecret": "sample_secret",
        }],
        "email": {"user": "", "password": "", "sender": "", "recipients": []},
    }
    with patch.object(eod_report, "OAuth1Session", FakeOAuth1Session), \
         patch.object(eod_report.requests, "get", side_effect=mock_get), \
         patch("render.socket.gethostname", return_value=""):
        _, html_out = eod_report.build_report(cfg, datetime(2026, 11, 19), watermark="SAMPLE DATA")

    with open(out_html_path, "w", encoding="utf-8") as f:
        f.write(html_out)
    print(f"Wrote sample preview HTML to {out_html_path}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--preview":
        target = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(__file__), "preview.html")
        generate_sample_preview(target)
    else:
        unittest.main()
