#!/usr/bin/env python3
"""Consolidated multi-location End of Day report, built from MX Merchant only.

Usage:
    python3 eod_report.py                      # today, send email
    python3 eod_report.py --date 2026-10-19    # specific day
    python3 eod_report.py --dry-run > out.html # render only, no email
"""
import argparse, json, smtplib, sys, time
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from zoneinfo import ZoneInfo

import requests
from requests_oauthlib import OAuth1Session

import render

MXM = "https://api.mxmerchant.com/checkout/v3/"
COLUMNS = ["Sale", "Return", "Refund", "Open Declines", "Total"]
api_calls = 0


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


def get_payments(token, merchant_id, start_utc, end_utc, tender="Any"):
    """All /payment records in the window, following offset pagination."""
    global api_calls
    params = {"merchantId": merchant_id, "transactionType": "Any", "tenderType": tender,
              "status": "Any", "source": "Any", "dateType": "Custom", "includeCustomer": "true",
              "startDate": start_utc, "endDate": end_utc, "limit": 100, "offset": 0}
    headers = {"Accept": "application/json", "Authorization": "Bearer " + token}
    records = []
    while True:
        for attempt in range(4):
            try:
                r = requests.get(MXM + "payment", params=params, headers=headers, timeout=30)
                api_calls += 1
                if r.status_code < 500:
                    break
            except (requests.ConnectionError, requests.Timeout):
                pass
            time.sleep(2 ** attempt)
        r.raise_for_status()
        body = r.json()
        page = body.get("records", [])
        # recordCount is not a reliable grand total; page until MXM returns nothing .
        if not page:
            return records
        records += page
        params["offset"] += len(page)


def fetch_transactions(token, merchant_id, start_utc, end_utc):
    # MXM's tenderType=Any query has been seen to miss cash records, so cash is
    # pulled separately. De-duped by id in case both return it.
    seen = {}
    for tender in ("Any", "Cash"):
        for tx in get_payments(token, merchant_id, start_utc, end_utc, tender):
            seen[tx["id"]] = tx
    # Only transactions tied to a customer (customerCode or customer.number) count.
    return [t for t in seen.values()
            if "customerCode" in t or "number" in (t.get("customer") or {})]


# ---------------------------------------------------------------- summary math

def summarize(transactions):
    """Totals by tx type for Approved/Settled, plus Open Declines and Total."""
    sums = {"Sale": 0.0, "Refund": 0.0, "Return": 0.0}
    by_invoice = {}
    for tx in transactions:
        if tx["status"] in ("Approved", "Settled"):
            sums[tx["type"]] = sums.get(tx["type"], 0.0) + float(tx["amount"])
        inv = tx.get("invoice") or tx.get("clientReference") or tx["id"]
        by_invoice.setdefault(inv, []).append(tx)

    # An invoice is an open decline when nothing on it was ever approved, and it
    # wasn't voided, isn't a return, and didn't come from the API (third-party quick-pay retries are noise).
    declines = 0.0
    for txs in by_invoice.values():
        approved = sum(float(t["amount"]) for t in txs if t["status"] in ("Approved", "Settled"))
        if (approved < 0.01
                and not any(t["status"] == "Voided" for t in txs)
                and not any(t["type"] == "Return" for t in txs)
                and not any(t.get("source") == "API" for t in txs)):
            declines += float(txs[0]["amount"])

    sums["Open Declines"] = declines
    sums["Total"] = sums["Sale"] + sums["Refund"] + sums["Return"]
    return sums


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


# ---------------------------------------------------------------- email

def send(cfg, subject, html):
    msg = MIMEText(html, "html")
    msg["From"], msg["To"], msg["Subject"] = cfg["sender"], ", ".join(cfg["recipients"]), subject
    with smtplib.SMTP(cfg.get("smtpHost", "smtp.gmail.com"), cfg.get("smtpPort", 587)) as s:
        s.starttls()
        s.login(cfg["user"], cfg["password"])
        s.sendmail(cfg["user"], cfg["recipients"], msg.as_string())


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--date", help="YYYY-MM-DD (default: today in the configured timezone)")
    ap.add_argument("--dry-run", action="store_true", help="print HTML to stdout, don't email")
    args = ap.parse_args()

    # Windows defaults to a legacy code page, which can't encode the report's HTML.
    sys.stdout.reconfigure(encoding="utf-8")
    with open(args.config, encoding="utf-8") as f:
        cfg = json.load(f)
    tz = ZoneInfo(cfg.get("timezone", "America/Chicago"))
    report_date = datetime.strptime(args.date, "%Y-%m-%d") if args.date else datetime.now(tz)
    date_str = report_date.strftime("%Y-%m-%d")
    windows = report_windows(report_date, tz)
    t0 = time.time()

    results = []
    overall = {p: dict.fromkeys(COLUMNS, 0.0) for p in windows}
    for loc in cfg["locations"]:
        try:
            token = get_access_token(loc["consumerKey"], loc["consumerSecret"])
            rows = {period: summarize(fetch_transactions(token, loc["merchantId"], start, end))
                    for period, (start, end) in windows.items()}
        except Exception as e:  # one bad merchant shouldn't kill the whole email
            print(f"[{loc['name']}] failed: {e}", file=sys.stderr)
            results.append({"name": loc["name"], "error": str(e)})
            continue
        for period, vals in rows.items():
            for c in COLUMNS:
                overall[period][c] += vals[c]
        results.append({"name": loc["name"], "rows": rows})

    title = f"{cfg['reportName']} for {date_str}"
    elapsed = int(time.time() - t0)
    html = render.render(title, report_date, tz, windows, results, overall, elapsed, api_calls,
                         brand=cfg.get("brand", "Reports"))

    if args.dry_run:
        print(html)
    else:
        send(cfg["email"], title, html)
        print(f"sent '{title}' to {cfg['email']['recipients']}", file=sys.stderr)


if __name__ == "__main__":
    main()
