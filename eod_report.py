#!/usr/bin/env python3
"""End of Day dashboard report, built from MX Merchant Checkout v3 APIs.

Usage:
    python3 eod_report.py                         # today, send email
    python3 eod_report.py --date 2026-11-22       # specific day
    python3 eod_report.py --dry-run > out.html    # render to stdout, no email
    python3 eod_report.py --dry-run --output out.html

MX Merchant API documentation references:
- Checkout API Overview: https://developer.mxmerchant.com/reference/introduction
- Get Payments (GET /v3/payment): https://developer.mxmerchant.com/reference/get-payment
- Get Batches (GET /v3/batch): https://developer.mxmerchant.com/reference/get-batches
- Get Settlement Report (GET /v3/report/volume): https://developer.mxmerchant.com/reference/get-settlement-report
- Get Deposits Report (GET /v3/report/ach/items): https://developer.mxmerchant.com/reference/get-deposits-report
- Get Expired Cards Report (GET /v3/report/cardexpiration): https://developer.mxmerchant.com/reference/get-expired-cards-report
- Recurring / Contracts (single-contract endpoints only documented):
  https://developer.mxmerchant.com/reference/get-a-contract
  https://developer.mxmerchant.com/reference/get-a-contract-subscription
"""
import argparse
import calendar
from datetime import date, datetime, timedelta, timezone
from email.mime.text import MIMEText
import hashlib
import json
import re
import smtplib
import sys
import time
from zoneinfo import ZoneInfo

import requests
from requests_oauthlib import OAuth1Session

import render

MXM = "https://api.mxmerchant.com/checkout/v3/"
COLUMNS = ["Sale", "Return", "Refund", "Open Declines", "Total"]
MAX_PAGES = 50
# Payments/OAuth are core. Everything else uses a shorter timeout and fewer retries
# so a hanging report endpoint cannot add minutes to the run (live: GET
# /v3/report/volume?merchants=... timed out at 30s x 5 attempts).
CORE_TIMEOUT = 30
AUX_TIMEOUT = 20
AUX_ATTEMPTS = 2
api_calls = 0

_SOURCE_LABELS = {
    "recurring": "Recurring",
    "invoice": "Invoice",
    "quickpay": "QuickPay",
    "quick pay": "QuickPay",
    "terminal": "Terminal",
    "link2pay": "Link2Pay",
    "order": "Order",
    "mxexpress": "mxExpress",
    "mxretail": "mxRetail",
    "api": "API",
    "bip": "BIP",
}

_ISO_RE = re.compile(
    r"^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})(?:\.(\d+))?(Z|[+-]\d{2}:?\d{2})?$"
)


# ---------------------------------------------------------------- helpers

def parse_utc_iso(ts):
    """Parse an MXM ISO-8601 timestamp into timezone-aware UTC datetime (Python 3.9+ safe)."""
    if not ts:
        return None
    s = str(ts).strip()
    m = _ISO_RE.match(s)
    if not m:
        try:
            d = datetime.strptime(s[:10], "%Y-%m-%d")
            return d.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    base = datetime.strptime(f"{m.group(1)} {m.group(2)}", "%Y-%m-%d %H:%M:%S")
    frac = m.group(3)
    if frac:
        base = base.replace(microsecond=int(frac[:6].ljust(6, "0")))
    tz_part = m.group(4)
    if not tz_part or tz_part == "Z":
        return base.replace(tzinfo=timezone.utc)
    tz_part = tz_part.replace(":", "")
    sign = 1 if tz_part[0] == "+" else -1
    off = timezone(timedelta(hours=sign * int(tz_part[1:3]), minutes=sign * int(tz_part[3:5])))
    return base.replace(tzinfo=off).astimezone(timezone.utc)


def parse_date_only(ts):
    """Extract a datetime.date from an ISO timestamp or MM/DD/YYYY string."""
    if not ts:
        return None
    s = str(ts).strip()
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        try:
            return datetime.strptime(s[:10], "%Y-%m-%d").date()
        except ValueError:
            return None
    if len(s) >= 10 and s[2] == "/" and s[5] == "/":
        try:
            return datetime.strptime(s[:10], "%m/%d/%Y").date()
        except ValueError:
            return None
    return None


def local_date_str(ts, tz):
    dt = parse_utc_iso(ts)
    if dt is not None:
        return dt.astimezone(tz).strftime("%Y-%m-%d")
    d = parse_date_only(ts)
    return d.isoformat() if d else ""


def _safe_float(val, default=0.0):
    if val is None or val == "":
        return default
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _safe_int(val, default=0):
    if val is None or val == "":
        return default
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def _normalize_source(raw):
    s = (raw or "").strip()
    if not s:
        return "Other"
    return _SOURCE_LABELS.get(s.lower(), s)


def _opaque_party_key(raw):
    """Stable non-PII key used only to count unique contracts/customers. Never rendered.

    Prefer contractId / subscriptionId when present; otherwise hash customerCode.
    Falls back to invoice / clientReference so a record still groups. The hash is
    truncated SHA-256; raw identifiers never leave this function.
    """
    parts = []
    cid = raw.get("contractId")
    if cid is None and isinstance(raw.get("contract"), dict):
        cid = raw["contract"].get("id")
    if cid is None:
        cid = raw.get("subscriptionId")
    if cid is not None and str(cid).strip() != "":
        parts.append("c:" + str(cid))
    code = raw.get("customerCode")
    if code is not None and str(code).strip() != "":
        parts.append("u:" + str(code))
    if not parts:
        inv = raw.get("invoice") or raw.get("clientReference")
        if inv is not None and str(inv).strip() != "":
            parts.append("i:" + str(inv))
    if not parts:
        return None
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]


def _is_offline_batch(batch):
    """Cash/check tenders, and the MX invoice/cash virtual device (MXMINV01), have no ACH deposit."""
    tender = (batch.get("tender_type") or "").strip().lower()
    if tender in ("cash", "check"):
        return True
    device = (batch.get("device") or "").strip().upper()
    # Observed live: MXMRCG01 = card, MXMINV01 = cash/invoice virtual batch.
    return device.startswith("MXMINV")


# ---------------------------------------------------------------- MXM API

def get_access_token(key, secret):
    """MXM OAuth 1.0a: request token -> access token (the request token doubles as verifier).
    Tokens last ~24h; this script is short-lived so it just fetches one per run."""
    global api_calls
    leg1 = OAuth1Session(key, client_secret=secret)
    rt = leg1.fetch_request_token(MXM + "oauth/1a/requesttoken")
    leg2 = OAuth1Session(key, client_secret=secret,
                         resource_owner_key=rt["oauth_token"],
                         resource_owner_secret=rt["oauth_token_secret"],
                         verifier=rt["oauth_token"])
    at = leg2.fetch_access_token(MXM + "oauth/1a/accesstoken")
    api_calls += 2
    return at["oauth_token"]


def _mxm_get(token, path, params, timeout=CORE_TIMEOUT, attempts=4):
    """GET a Checkout v3 endpoint with retries on transient 5xx/429/network errors."""
    global api_calls
    headers = {"Accept": "application/json", "Authorization": "Bearer " + token}
    r = None
    tries = max(1, int(attempts))
    for attempt in range(tries):
        try:
            r = requests.get(MXM + path, params=params, headers=headers, timeout=timeout)
            api_calls += 1
            if r.status_code < 500 and r.status_code != 429:
                break
        except (requests.ConnectionError, requests.Timeout):
            pass
        if attempt < tries - 1:
            time.sleep(min(2 ** attempt, 2))
    if r is None:
        raise RuntimeError(f"MXM GET {path} failed after retries (no response)")
    r.raise_for_status()
    return r.json()


def _paginate(token, path, base_params, page_size=100, max_pages=MAX_PAGES,
              timeout=CORE_TIMEOUT, attempts=4):
    """Offset-paginate an MXM Checkout v3 list endpoint.
    recordCount is not a reliable grand total on MXM endpoints, so page until empty
    or until a repeated page / max_pages guard trips."""
    params = dict(base_params)
    params["limit"] = page_size
    params["offset"] = 0
    records = []
    seen_ids = set()

    for _ in range(max_pages):
        body = _mxm_get(token, path, params, timeout=timeout, attempts=attempts)
        if isinstance(body, list):
            page = body
        else:
            page = body.get("records") or []
        if not page:
            break

        # Guard against endpoints that ignore offset and return the same page again.
        page_fps = [
            rec.get("id") if (isinstance(rec, dict) and rec.get("id") is not None)
            else json.dumps(rec, sort_keys=True, default=str)
            for rec in page
        ]
        if all(fp in seen_ids for fp in page_fps):
            break
        seen_ids.update(page_fps)

        records.extend(page)
        params["offset"] += len(page)
    return records


# ---------------------------------------------------------------- payments + privacy filter

def _sanitize_payment(raw):
    """Drop all customer/cardholder PII from a Get Payments record immediately.
    Docs: https://developer.mxmerchant.com/reference/get-payment"""
    created_dt = parse_utc_iso(raw.get("created"))
    return {
        "id": raw.get("id"),
        "created_dt": created_dt,
        "type": raw.get("type") or "",
        "status": raw.get("status") or "",
        "amount": _safe_float(raw.get("amount")),
        "source": _normalize_source(raw.get("source")),
        "tender_type": raw.get("tenderType") or "",
        # Used solely in-memory to group retry attempts for Open Declines; never rendered.
        "invoice_key": raw.get("invoice") or raw.get("clientReference") or raw.get("id"),
        # Hashed contract/customer key for unique-failure counts only; never rendered.
        "party_key": _opaque_party_key(raw),
    }


def _is_money_out_type(t):
    return str(t or "").strip().lower() in ("refund", "return")


def fetch_payments_for_windows(token, merchant_id, windows):
    """Fetch payments once over the union of all windows and bucket into each period.

    Uses GET /checkout/v3/payment with includeCustomer=false to strip the nested
    customer object at the API boundary (https://developer.mxmerchant.com/reference/get-payment).
    MXM's tenderType=Any query can miss Cash records, so Any and Cash are both pulled
    and deduplicated by payment id.
    """
    parsed_windows = {
        period: (parse_utc_iso(start_s), parse_utc_iso(end_s))
        for period, (start_s, end_s) in windows.items()
    }
    union_start = min(s for s, _ in parsed_windows.values()).strftime("%Y-%m-%dT%H:%M:%SZ")
    union_end = max(e for _, e in parsed_windows.values()).strftime("%Y-%m-%dT%H:%M:%SZ")

    seen = {}
    # (tender, transactionType) passes. The extra Refund-only pass is a safety net: money
    # going out must never depend on the general "Any" listing returning it.
    passes = [("Any", "Any"), ("Cash", "Any"), ("Any", "Refund")]
    for tender, txn_type in passes:
        params = {
            "merchantId": merchant_id,
            "transactionType": txn_type,
            "tenderType": tender,
            "status": "Any",
            "source": "Any",
            "dateType": "Custom",
            "includeCustomer": "false",
            "startDate": union_start,
            "endDate": union_end,
        }
        try:
            recs = _paginate(token, "payment", params, page_size=100)
        except Exception as e:
            if txn_type == "Any":
                raise
            # Safety-net pass only: never let it break the report.
            print(f"[payments] optional transactionType={txn_type} pass failed: {e}", file=sys.stderr)
            continue
        for tx in recs:
            if tx.get("id") is None:
                continue
            # Customer-tied rule (from orig) applies to everything EXCEPT refunds/returns.
            # With includeCustomer=false the nested customer object is stripped, and a
            # refund record may carry no top-level customerCode, so the rule would
            # silently drop those refunds if we required a customer link.
            tied = "customerCode" in tx or "number" in (tx.get("customer") or {})
            if tied or _is_money_out_type(tx.get("type")):
                # Key on (id, type) so a refund can never overwrite the sale it refunds.
                seen[(tx["id"], str(tx.get("type") or ""))] = _sanitize_payment(tx)

    bucketed = {period: [] for period in windows}
    for tx in seen.values():
        cdt = tx["created_dt"]
        if cdt is None:
            continue
        for period, (w_start, w_end) in parsed_windows.items():
            if w_start <= cdt <= w_end:
                bucketed[period].append(tx)
    return bucketed


# ---------------------------------------------------------------- summary math

def summarize(transactions):
    """Totals by tx type for Approved/Settled, plus Open Declines and Total."""
    sums = {"Sale": 0.0, "Refund": 0.0, "Return": 0.0}
    by_invoice = {}
    for tx in transactions:
        if tx["status"] in ("Approved", "Settled"):
            ttype = tx["type"]
            amt = tx["amount"]
            if _is_money_out_type(ttype):
                ttype = ttype.strip().capitalize()
                amt = -abs(amt)  # money out is always negative, whatever sign MX returns
            sums[ttype] = sums.get(ttype, 0.0) + amt
        by_invoice.setdefault(tx["invoice_key"], []).append(tx)

    # Open Declines: one amount per still-open invoice group (not the sum of retries).
    declines = 0.0
    for txs in by_invoice.values():
        if _is_open_decline_group(txs):
            declines += txs[0]["amount"]

    sums["Open Declines"] = declines
    sums["Total"] = sums["Sale"] + sums["Refund"] + sums["Return"]
    return sums


def summarize_revenue_split(transactions):
    """Split Approved/Settled Sale revenue into Recurring (contracts) vs. One-Off & Invoices.

    Uses Get Payments `source` field (https://developer.mxmerchant.com/reference/get-payment):
    documented values include Recurring, Invoice, QuickPay/quickPay, Terminal, Link2Pay,
    Order, mxExpress, mxRetail, API, BIP. Contract auto-billing uses source == "Recurring".
    """
    recurring_amt = 0.0
    recurring_cnt = 0
    one_off_amt = 0.0
    one_off_cnt = 0
    by_source = {}

    for tx in transactions:
        if tx["status"] not in ("Approved", "Settled") or tx["type"] != "Sale":
            continue
        amt = tx["amount"]
        src = tx["source"] or "Other"
        by_source[src] = by_source.get(src, 0.0) + amt
        if src.lower() == "recurring":
            recurring_amt += amt
            recurring_cnt += 1
        else:
            one_off_amt += amt
            one_off_cnt += 1

    return {
        "recurring_amount": recurring_amt,
        "recurring_count": recurring_cnt,
        "one_off_amount": one_off_amt,
        "one_off_count": one_off_cnt,
        "total_revenue": recurring_amt + one_off_amt,
        "by_source": by_source,
    }


def _is_open_decline_group(txs):
    """Same Open Declines rule as summarize() / the original eod_report.py.

    An invoice group is an open decline when nothing on it was ever Approved/Settled,
    it was not Voided, is not a Return, and did not come from source == API
    (third-party quick-pay retries are treated as noise).
    The dollar figure is the first record's amount, not the sum of retry attempts.
    """
    approved = sum(t["amount"] for t in txs if t["status"] in ("Approved", "Settled"))
    return (
        approved < 0.01
        and not any(t["status"] == "Voided" for t in txs)
        and not any(t["type"] == "Return" for t in txs)
        and not any(t["source"] == "API" for t in txs)
    )


def summarize_failed_recurring(transactions):
    """Failed Recurring, consistent with the original Open Declines math.

    Open count / amount use the same invoice-group rules as summarize()["Open Declines"],
    restricted to groups that include a source = Recurring payment
    (https://developer.mxmerchant.com/reference/get-payment). That way retries and
    later-successful invoices are not added into the dollar total, and the open
    recurring amount is a subset of the Declines KPI.

    Also reports:
      - attempts / attempts_amount: every status=Declined, source=Recurring payment
      - unique_count: unique contracts/customers (hashed party_key) with a Recurring decline
      - unique_invoices: unique invoice_key values with a Recurring decline
    """
    by_invoice = {}
    for tx in transactions:
        by_invoice.setdefault(tx["invoice_key"], []).append(tx)

    attempts = 0
    attempts_amount = 0.0
    unique_parties = set()
    unique_invoices = set()
    for tx in transactions:
        if tx["status"].strip().lower() == "declined" and (tx["source"] or "").lower() == "recurring":
            attempts += 1
            attempts_amount += tx["amount"]
            unique_invoices.add(tx["invoice_key"])
            unique_parties.add(tx.get("party_key") or tx["invoice_key"])

    open_count = 0
    open_amount = 0.0
    recovered_invoices = 0
    recovered_attempts = 0
    recovered_amount = 0.0
    for txs in by_invoice.values():
        rec_declines = [
            t for t in txs
            if t["status"].strip().lower() == "declined"
            and (t["source"] or "").lower() == "recurring"
        ]
        if any((t["source"] or "").lower() == "recurring" for t in txs):
            if _is_open_decline_group(txs):
                open_count += 1
                open_amount += txs[0]["amount"]
        if rec_declines and any(t["status"] in ("Approved", "Settled") for t in txs):
            recovered_invoices += 1
            recovered_attempts += len(rec_declines)
            recovered_amount += sum(t["amount"] for t in rec_declines)

    return {
        # count/amount stay the open figures so existing callers remain consistent.
        "count": open_count,
        "amount": open_amount,
        "open_count": open_count,
        "open_amount": open_amount,
        "attempts": attempts,
        "attempts_amount": attempts_amount,
        "unique_count": len(unique_parties),
        "unique_invoices": len(unique_invoices),
        "recovered_invoices": recovered_invoices,
        "recovered_attempts": recovered_attempts,
        "recovered_amount": recovered_amount,
    }


# ---------------------------------------------------------------- batch & deposit reconciliation

def _fetch_batches(token, merchant_id, start_utc, end_utc, tz):
    """GET /checkout/v3/batch?status=Closed (https://developer.mxmerchant.com/reference/get-batches)."""
    params = {
        "merchantId": merchant_id,
        "dateType": "Custom",
        "startDate": start_utc,
        "endDate": end_utc,
        "status": "Closed",
    }
    raw_batches = _paginate(
        token, "batch", params, page_size=100,
        timeout=AUX_TIMEOUT, attempts=AUX_ATTEMPTS,
    )
    batches = []
    for b in raw_batches:
        closed_ts = b.get("closed") or b.get("opened")
        closed_dt = parse_utc_iso(closed_ts)
        closed_local_date = local_date_str(closed_ts, tz)
        net_val = b.get("netAmount")
        if net_val is None or net_val == "":
            net_val = b.get("netTotal")
        batches.append({
            "id": b.get("id"),
            "reference": str(b.get("reference") or ""),
            "closed_ts": closed_dt,
            "closed_date": closed_local_date,
            "sale_count": _safe_int(b.get("saleCount")),
            "sale_amount": _safe_float(b.get("saleAmount")),
            "return_count": _safe_int(b.get("returnCount")),
            "return_amount": _safe_float(b.get("returnAmount")),
            "net_count": _safe_int(b.get("netCount")),
            "net_amount": _safe_float(net_val),
            "tender_type": (b.get("tenderType") or "Card").strip(),
            "device": (b.get("device") or "").strip(),
        })
    batches.sort(
        key=lambda x: (x["closed_ts"] or datetime.min.replace(tzinfo=timezone.utc), str(x["reference"])),
        reverse=True,
    )
    return batches


def _fetch_settlement_volume(token, merchant_id, start_mmddyyyy, end_mmddyyyy, tz):
    """GET /checkout/v3/report/volume?groupBy=batch
    Docs: https://developer.mxmerchant.com/reference/get-settlement-report
    Note: query parameter for merchant ID is `merchants` (not `merchantId`)."""
    params = {
        "merchants": merchant_id,
        "startDate": start_mmddyyyy,
        "endDate": end_mmddyyyy,
        "groupBy": "batch",
    }
    recs = _paginate(token, "report/volume", params, page_size=100)
    by_batch_id = {}
    by_batch_num = {}
    total_amount = 0.0
    for r in recs:
        amt = _safe_float(r.get("totalAmount"))
        total_amount += amt
        info = {
            "batch_id": r.get("batchNumberId"),
            "batch_number": str(r.get("batchNumber") or ""),
            "clearing_ref": str(r.get("clearingReference") or ""),
            "cube_date": local_date_str(r.get("cubeDate"), tz),
            "total_amount": amt,
        }
        if info["batch_id"] is not None:
            by_batch_id[str(info["batch_id"])] = info
        if info["batch_number"]:
            by_batch_num[info["batch_number"]] = info
        if info["clearing_ref"]:
            by_batch_num[info["clearing_ref"]] = info
    return {
        "available": True,
        "total_amount": total_amount,
        "by_batch_id": by_batch_id,
        "by_batch_num": by_batch_num,
    }


def _fetch_ach_deposits(token, merchant_id, start_mmddyyyy, end_mmddyyyy, tz):
    """GET /checkout/v3/report/ach/items
    Docs: https://developer.mxmerchant.com/reference/get-deposits-report
    Strips bank routing/account last-4 and trace numbers."""
    params = {
        "merchantId": merchant_id,
        "startDate": start_mmddyyyy,
        "endDate": end_mmddyyyy,
    }
    recs = _paginate(token, "report/ach/items", params, page_size=100)
    deposits = []
    total_credits = 0.0
    total_debits = 0.0
    total_net = 0.0
    deposit_count = 0
    for r in recs:
        credit = _safe_float(r.get("creditAmount"))
        debit = _safe_float(r.get("debitAmount"))
        net = _safe_float(r.get("netAmount"))
        desc = (r.get("achCodeDescription") or "").strip()
        work_date = local_date_str(r.get("workOfDate"), tz)
        trans_date = local_date_str(r.get("transmissionDate"), tz)
        total_credits += credit
        total_debits += debit
        total_net += net
        is_dep = credit > 0 or "DEPOSIT" in desc.upper()
        if is_dep:
            deposit_count += 1
        deposits.append({
            "work_date": work_date,
            "transmission_date": trans_date,
            "description": desc,
            "credit_amount": credit,
            "debit_amount": debit,
            "net_amount": net,
            "is_deposit": is_dep,
        })
    return {
        "available": True,
        "items": deposits,
        "total_credits": total_credits,
        "total_debits": total_debits,
        "total_net": total_net,
        "deposit_count": deposit_count,
    }


def fetch_batch_reconciliation(token, merchant_id, report_date, tz, lookback_days=7, settlement_lag_days=2):
    """Fetch the last 7 days of closed batches. Deposit matching is not attempted.

    Observed on a TSYS-funded merchant:
    - GET /checkout/v3/report/volume?merchants=... timed out at 30s (retried).
    - The same endpoint with merchantId returned HTTP 200 and 0 records.
    - GET /checkout/v3/report/ach/items?merchantId=... returned HTTP 200 and 0
      records (7d and 30d, either date format); merchants= returned 404.
    Those calls are therefore skipped so they cannot stall the nightly run.
    The Report API at api2.mxmerchant.com/report/v1/tsys/ach is documented
    (https://developer.mxmerchant.com/reference/tsys-ach-report) but lives on a
    different host and is documented for Basic / OAuth 1.0a with consumer
    credentials, not the Checkout v3 Bearer access token, so it is not called.

    settlement_lag_days is kept for config compatibility and is unused.
    On one TSYS-funded merchant, bank deposits matched closed card batches by
    exact amount with a 1-business-day lag. A 1–3 business-day window is the
    right rule if deposit data becomes available later.
    """
    d_end = datetime(report_date.year, report_date.month, report_date.day)
    d_start = d_end - timedelta(days=lookback_days - 1)
    start_utc = d_start.replace(tzinfo=tz).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    end_utc = d_end.replace(hour=23, minute=59, second=59, tzinfo=tz).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    try:
        batches = _fetch_batches(token, merchant_id, start_utc, end_utc, tz)
    except Exception as e:
        return {
            "batches_error": str(e),
            "batches": [],
            "settlement": {"available": False},
            "deposits": {"available": False},
            "unmatched_count": 0,
            "deposit_status_note": (
                "Deposit data is not available from the MX Checkout API "
                "(likely TSYS funding). Confirm deposits with your bank."
            ),
        }

    for b in batches:
        if _is_offline_batch(b):
            b["match_status"] = "Offline tender"
            b["match_level"] = "muted"
        elif abs(b["net_amount"]) < 0.01:
            b["match_status"] = "Zero net"
            b["match_level"] = "muted"
        else:
            b["match_status"] = "Check bank"
            b["match_level"] = "muted"

    return {
        "batches": batches,
        "settlement": {"available": False},
        "deposits": {"available": False},
        "unmatched_count": 0,
        "deposit_status_note": (
            "Deposit data is not available from the MX Checkout API for this "
            "merchant (likely TSYS funding). Confirm deposits with your bank."
        ),
    }



# ---------------------------------------------------------------- recurring billing health

def _fetch_expiring_cards(token, merchant_id, report_date):
    """GET /checkout/v3/report/cardexpiration for next 30 and 60 days.
    Docs: https://developer.mxmerchant.com/reference/get-expired-cards-report
    Strips all customer names, contact info, and card last-4 immediately."""
    start_d = date(report_date.year, report_date.month, report_date.day)
    end_30 = start_d + timedelta(days=30)
    end_60 = start_d + timedelta(days=60)
    params = {
        "merchantId": merchant_id,
        "dateRange": "Custom",
        "startDate": start_d.strftime("%m/%d/%Y"),
        "endDate": end_60.strftime("%m/%d/%Y"),
        "expiredOnly": "false",
    }
    recs = _paginate(
        token, "report/cardexpiration", params, page_size=100,
        timeout=AUX_TIMEOUT, attempts=AUX_ATTEMPTS,
    )
    exp_30 = exp_30_contract = 0
    exp_60 = exp_60_contract = 0

    for r in recs:
        # Discard customerName, accountNumberLast4, primaryContact, cardId, customerId.
        exp_d = parse_date_only(r.get("expirationDate"))
        if exp_d is None:
            continue
        has_contract = bool(r.get("hasContract"))
        if start_d <= exp_d <= end_60:
            exp_60 += 1
            if has_contract:
                exp_60_contract += 1
        if start_d <= exp_d <= end_30:
            exp_30 += 1
            if has_contract:
                exp_30_contract += 1

    return {
        "available": True,
        "expiring_30": exp_30,
        "expiring_30_contract": exp_30_contract,
        "expiring_60": exp_60,
        "expiring_60_contract": exp_60_contract,
    }


def _add_months(d, months):
    month = d.month - 1 + months
    year = d.year + month // 12
    month = month % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _truthy(val):
    if val is True or val == 1:
        return True
    if val is False or val is None or val == 0:
        return False
    return str(val).strip().lower() in ("true", "yes", "1", "y")


_INTERVAL_ALIASES = {
    "once": "once", "one": "once", "onetime": "once", "one-time": "once", "one time": "once",
    "daily": "daily", "day": "daily", "days": "daily",
    "weekly": "weekly", "week": "weekly", "weeks": "weekly", "wk": "weekly",
    "monthly": "monthly", "month": "monthly", "months": "monthly", "mo": "monthly",
    "yearly": "yearly", "year": "yearly", "years": "yearly",
    "annual": "yearly", "annually": "yearly",
}


def _normalize_interval(raw):
    """Map live/documented interval strings to Once/Daily/Weekly/Monthly/Yearly.

    Documented values: Once, Daily, Weekly, Monthly, Yearly
    (https://developer.mxmerchant.com/docs/glossary). Unrecognized values return None
    so the caller can count only the first (nextBillDate) occurrence and label it.
    """
    s = (raw or "").strip().lower()
    if not s:
        return None
    return _INTERVAL_ALIASES.get(s)


def _advance_bill_date(d, interval, every):
    """Next scheduled date after d, using interval + every (live field `every`)."""
    every = max(1, int(every or 1))
    if interval == "daily":
        return d + timedelta(days=every)
    if interval == "weekly":
        return d + timedelta(days=7 * every)
    if interval == "monthly":
        return _add_months(d, every)
    if interval == "yearly":
        return _add_months(d, 12 * every)
    return None


def _iter_bill_dates(start_d, interval, every, window_end, first_only=False):
    """Yield scheduled dates from start_d through window_end.

    Assumption: additional runs occur every `every` units of `interval` starting
    at nextBillDate (weekly / every=1 => +7 days; monthly / every=1 => +1 calendar
    month, clamping the day if needed; daily / yearly accordingly; once => no
    further dates). If interval is unrecognized, only start_d is yielded.
    """
    if start_d is None:
        return
    if first_only or interval in (None, "once"):
        if start_d <= window_end:
            yield start_d
        return
    cur = start_d
    steps = 0
    while cur <= window_end and steps < 400:
        yield cur
        nxt = _advance_bill_date(cur, interval, every)
        if nxt is None or nxt <= cur:
            return
        cur = nxt
        steps += 1


def _first_occurrence_on_or_after(start_d, interval, every, on_or_after):
    """Fallback when nextBillDate is missing: walk startDate forward."""
    if start_d is None:
        return None
    if interval in (None, "once"):
        return start_d
    cur = start_d
    steps = 0
    while cur < on_or_after and steps < 400:
        nxt = _advance_bill_date(cur, interval, every)
        if nxt is None or nxt <= cur:
            return None
        cur = nxt
        steps += 1
    return cur


def _pick_contract_field(raw, sub, *keys):
    for k in keys:
        if raw.get(k) not in (None, ""):
            return raw.get(k)
        if sub and sub.get(k) not in (None, ""):
            return sub.get(k)
    return None


def _parse_every(interval_raw, every_raw):
    """Live values: Weekly + every='4 Weeks'/'12 Weeks'/'24 Weeks' (=> every N weeks);
    Yearly + every='<Month name>' (=> once a year); Monthly + 'N Months'.
    Returns the integer multiplier for the interval unit."""
    s = str(every_raw or "").strip().lower()
    m = re.match(r"^(\d+)", s)
    if m:
        return max(1, int(m.group(1)))
    return 1


def _cycle_days(interval, every):
    if interval == "daily":
        return every
    if interval == "weekly":
        return 7 * every
    if interval == "monthly":
        return 30 * every
    if interval == "yearly":
        return 365 * every
    return None


def _sanitize_contract(raw):
    """Keep only aggregate-safe contract fields. Never copy customerName, name,
    declinedReason, emails, or nested customer objects.
    Live list keys (GET /checkout/v3/contract): amount, grandTotalAmount, every,
    interval, on, nextBillDate, startDate, status, contractLastPaymentDate,
    hasDeclinedPayment, lastInvoiceDate, type — plus PII keys customerName/name
    which are dropped here.
    """
    if not isinstance(raw, dict):
        return None
    sub = raw.get("subscription") if isinstance(raw.get("subscription"), dict) else {}
    return {
        "status": str(_pick_contract_field(raw, sub, "status") or "").strip(),
        # Live data: grandTotalAmount is a merchant-wide constant (same value on every
        # contract), so only the per-run `amount` is meaningful.
        "amount": _safe_float(_pick_contract_field(raw, sub, "amount", "totalAmount")),
        "interval_raw": _pick_contract_field(raw, sub, "interval") or "",
        "every": _parse_every(_pick_contract_field(raw, sub, "interval") or "",
                              _pick_contract_field(raw, sub, "every", "frequency")),
        "next_bill_date": parse_date_only(_pick_contract_field(raw, sub, "nextBillDate", "nextRunDate")),
        "start_date": parse_date_only(_pick_contract_field(raw, sub, "startDate")),
        "last_payment_date": parse_date_only(
            _pick_contract_field(raw, sub, "contractLastPaymentDate", "lastPaymentDate")
        ),
        "has_declined_payment": _truthy(_pick_contract_field(raw, sub, "hasDeclinedPayment")),
    }


def _expected_collections(contract, window_start, window_end):
    """Return (amount_in_window, used_first_occurrence_only)."""
    amt = contract["amount"]
    if amt <= 0:
        return 0.0, False
    interval = _normalize_interval(contract["interval_raw"])
    first_only = interval is None
    next_d = contract["next_bill_date"]
    if next_d is None:
        next_d = _first_occurrence_on_or_after(
            contract["start_date"], interval, contract["every"], window_start
        )
    if next_d is None:
        return 0.0, first_only
    total = 0.0
    for d in _iter_bill_dates(next_d, interval, contract["every"], window_end, first_only=first_only):
        if window_start <= d <= window_end:
            total += amt
    return total, first_only and (window_start <= next_d <= window_end)


def _fetch_contracts_summary(token, merchant_id, report_date):
    """Active contracts, 7d/30d expected collections, and health aggregates.

    GET /checkout/v3/contract is not in the public list-endpoint docs but has
    been observed to return a paginated list (HTTP 200). Fail-soft if the call
    errors. PII is stripped immediately.
    """
    try:
        recs = _paginate(
            token, "contract", {"merchantId": merchant_id},
            page_size=100, max_pages=30,
            timeout=AUX_TIMEOUT, attempts=AUX_ATTEMPTS,
        )
    except Exception as e:
        return {
            "available": False,
            "reason": f"unavailable (list-contracts request failed: {e})",
        }

    if not isinstance(recs, list):
        return {"available": False, "reason": "unavailable (unexpected contract payload)"}

    report_d = date(report_date.year, report_date.month, report_date.day)
    # Upcoming collections: tomorrow through the last day of this month.
    start_d = report_d + timedelta(days=1)
    nm = date(report_d.year + (report_d.month == 12), report_d.month % 12 + 1, 1)
    end_month = nm - timedelta(days=1)
    stale_cutoff = report_d - timedelta(days=45)

    active_count = 0
    expected_rest = 0.0
    first_only_count = 0
    declined_payment_count = 0
    no_payment_45d = 0
    no_payment_45d_never = 0

    for raw in recs:
        c = _sanitize_contract(raw)
        if c is None:
            continue
        if c["status"].lower() != "active":
            continue
        active_count += 1
        if c["has_declined_payment"]:
            declined_payment_count += 1
        # "Behind" = no payment within one billing cycle + 14 days grace.
        # Yearly contracts are not expected to pay every 45 days, so judge each by its own cycle.
        cyc = _cycle_days(_normalize_interval(c["interval_raw"]), c["every"])
        if cyc is not None:
            grace_cutoff = report_d - timedelta(days=cyc + 14)
            ref = c["last_payment_date"] or c["start_date"]
            if ref is not None and ref <= grace_cutoff:
                no_payment_45d += 1
                if c["last_payment_date"] is None:
                    no_payment_45d_never += 1

        if start_d <= end_month:
            amt, fo = _expected_collections(c, start_d, end_month)
        else:
            amt, fo = 0.0, False
        expected_rest += amt
        if fo:
            first_only_count += 1

    return {
        "available": True,
        "active_count": active_count,
        "expected_rest_of_month": expected_rest,
        "expected_window_start": start_d.isoformat(),
        "expected_window_end": end_month.isoformat(),
        "first_only_count": first_only_count,
        "declined_payment_count": declined_payment_count,
        "no_payment_45d": no_payment_45d,
        "no_payment_45d_never": no_payment_45d_never,
    }



def fetch_recurring_health(token, merchant_id, report_date):
    try:
        cards = _fetch_expiring_cards(token, merchant_id, report_date)
    except Exception as e:
        cards = {"available": False, "reason": f"unavailable ({e})"}

    contracts = _fetch_contracts_summary(token, merchant_id, report_date)
    return {"expiring_cards": cards, "contracts": contracts}


# ---------------------------------------------------------------- windows & email

def report_windows(report_date, tz):
    """[start, end] in UTC ISO for the local day, Sun-to-date week, and month-to-date."""
    def utc(dt):
        return dt.replace(tzinfo=tz).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    d = datetime(report_date.year, report_date.month, report_date.day)
    end = utc(d.replace(hour=23, minute=59, second=59))
    windows = {"Day": (utc(d), end)}
    # Sunday-start week
    windows["Week to date"] = (utc(d - timedelta(days=(d.weekday() + 1) % 7)), end)
    windows["Month to date"] = (utc(d.replace(day=1)), end)
    return windows


def send(cfg, subject, html):
    msg = MIMEText(html, "html")
    msg["From"], msg["To"], msg["Subject"] = cfg["sender"], ", ".join(cfg["recipients"]), subject
    with smtplib.SMTP(cfg.get("smtpHost", "smtp.gmail.com"), cfg.get("smtpPort", 587)) as s:
        s.starttls()
        s.login(cfg["user"], cfg["password"])
        s.sendmail(cfg["user"], cfg["recipients"], msg.as_string())


# ---------------------------------------------------------------- pipeline

def build_report(cfg, report_date, *, watermark=None):
    global api_calls
    api_calls = 0
    tz = ZoneInfo(cfg.get("timezone", "America/Chicago"))
    date_str = report_date.strftime("%Y-%m-%d")
    windows = report_windows(report_date, tz)
    lookback_days = _safe_int(cfg.get("batchLookbackDays"), 7)
    lag_days = _safe_int(cfg.get("settlementLagDays"), 2)
    t0 = time.time()

    results = []
    overall = {p: dict.fromkeys(COLUMNS, 0.0) for p in windows}
    for loc in cfg["locations"]:
        try:
            token = get_access_token(loc["consumerKey"], loc["consumerSecret"])
            bucketed = fetch_payments_for_windows(token, loc["merchantId"], windows)
            rows = {period: summarize(txs) for period, txs in bucketed.items()}
            rev_split = {period: summarize_revenue_split(txs) for period, txs in bucketed.items()}
            failed_rec = {period: summarize_failed_recurring(txs) for period, txs in bucketed.items()}
        except Exception as e:
            print(f"[{loc['name']}] failed: {e}", file=sys.stderr)
            results.append({
                "name": loc["name"],
                "error": str(e),
                "reconciliation": {"batches_error": str(e), "batches": [], "unmatched_count": 0},
                "recurring_health": None,
            })
            continue

        for period, vals in rows.items():
            for c in COLUMNS:
                overall[period][c] += vals[c]

        reconciliation = fetch_batch_reconciliation(
            token, loc["merchantId"], report_date, tz,
            lookback_days=lookback_days, settlement_lag_days=lag_days,
        )
        recurring_health = fetch_recurring_health(token, loc["merchantId"], report_date)

        results.append({
            "name": loc["name"],
            "rows": rows,
            "revenue_split": rev_split,
            "failed_recurring": failed_rec,
            "reconciliation": reconciliation,
            "recurring_health": recurring_health,
        })

    title = f"{cfg['reportName']} for {date_str}"
    elapsed = int(time.time() - t0)
    html_out = render.render(
        title, report_date, tz, windows, results, overall, elapsed, api_calls,
        brand=cfg.get("brand", "Reports"), watermark=watermark,
    )
    return title, html_out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--date", help="YYYY-MM-DD (default: today in the configured timezone)")
    ap.add_argument("--dry-run", action="store_true", help="render HTML without sending email")
    ap.add_argument("--output", help="write HTML to a UTF-8 file instead of stdout (use with --dry-run)")
    args = ap.parse_args()

    # Windows defaults to a legacy code page, which can't encode the report's HTML.
    sys.stdout.reconfigure(encoding="utf-8")
    with open(args.config, encoding="utf-8") as f:
        cfg = json.load(f)
    tz = ZoneInfo(cfg.get("timezone", "America/Chicago"))
    report_date = datetime.strptime(args.date, "%Y-%m-%d") if args.date else datetime.now(tz)

    title, html_out = build_report(cfg, report_date)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as out_f:
            out_f.write(html_out)
        print(f"wrote preview to {args.output} (no email sent)", file=sys.stderr)
    if args.dry_run:
        if not args.output:
            print(html_out)
    else:
        send(cfg["email"], title, html_out)
        print(f"sent '{title}' to {cfg['email']['recipients']}", file=sys.stderr)


if __name__ == "__main__":
    main()
