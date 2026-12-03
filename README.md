# mxm-end-of-day-report

A small Python script that emails one consolidated End of Day sales report across multiple
[MX Merchant](https://www.mxmerchant.com/) accounts. It needs nothing but MX Merchant API
keys and an SMTP login: no database, no web server.

Each run pulls payments live from every location and sends one HTML email with:

- Headline numbers for the day (and month-to-date net)
- Day, Week (Sun-Sat) and Month tables, one row per location plus an "All clinics" total when you have more than one location
- Revenue, Refunds, Net and Declines columns
- Revenue split into recurring vs one-off / invoice
- Failed recurring (open declines that came from contract billing, plus recoveries after retry)
- Recent closed batches, so you can check them against your bank (deposit matching is not attempted yet)
- Recurring billing health: active contracts, upcoming collections through month end, and stored cards expiring in the next 30 / 60 days

If one location's API call fails, its row shows the error and the rest of the email still goes out.
Auxiliary endpoints (batches, contracts, card expiration) fail soft: the core sales figures still go out.

![Sample report email with fictional data](docs/sample-email.png)

Sample with fictional data ([HTML version](docs/sample-email.html)).

## Quick start

Requires Python 3.9 or newer.

```bash
git clone https://github.com/dfraleigh/mxm-end-of-day-report.git
cd mxm-end-of-day-report
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp config.example.json config.json
```

Fill in `config.json`, then preview without sending anything:

```bash
.venv/bin/python eod_report.py --dry-run --output preview.html
```

New to Python, Gmail app passwords or scheduling, or on Windows? Follow
[docs/SETUP.md](docs/SETUP.md), which covers everything step by step.

## Usage

```bash
python eod_report.py                              # today, send the email
python eod_report.py --date 2026-10-19            # a specific day
python eod_report.py --dry-run                    # print the HTML, send nothing
python eod_report.py --dry-run --output out.html  # write a preview file, send nothing
python eod_report.py --config other.json          # use a different config file
```

Offline unit tests (mocked API, no keys or email):

```bash
python -m unittest test_eod_report.py
```

To regenerate the fictional sample email used in this README:

```bash
python test_eod_report.py --preview docs/sample-email.html
```

## Configuration

| Field | Meaning |
|---|---|
| `reportName` | Report title. The date is appended, and it is also the email subject. |
| `brand` | Small label above the title. Optional. |
| `timezone` | IANA timezone that defines "today" and the day boundaries. |
| `locations` | One entry per MX Merchant account: `name`, `merchantId`, `consumerKey`, `consumerSecret`. |
| `batchLookbackDays` | How many local days of closed batches to list. Optional, default 7. |
| `settlementLagDays` | Reserved for future batch-to-deposit matching. Optional, default 2. Unused while deposit data is unavailable. |
| `email.user`, `email.password` | SMTP login. For Gmail, use an app password. |
| `email.smtpHost`, `email.smtpPort` | Any SMTP server that supports STARTTLS. Defaults to Gmail on port 587. |
| `email.sender` | The From line. |
| `email.recipients` | List of addresses. All go on the To line of one email. |

`config.json` holds live credentials and is ignored by git. Never commit it. MX Merchant keys are full-access keys into your vault, so treat them like a username and password.

## How the numbers work

- **Windows:** local midnight to 23:59:59 in `timezone`. Week starts on Sunday, and week and month run through the report date.
- **Revenue:** sum of Sale payments with status Approved or Settled.
- **Refunds:** sum of Return and Refund payments with status Approved or Settled. Money-out payments are counted even when no customer is attached. A second Refund-only query backs up the main payment listing, so a refund cannot be missed just because the general listing omitted it.
- **Net:** Revenue minus Refunds. Declines are not included.
- **Declines:** invoices with no approved amount that are not voided, not a return, and not API-sourced. Each counts once, at the amount of its first attempt.
- **Revenue mix:** Approved/Settled Sales split by payment `source`. `Recurring` is contract auto-billing; everything else is one-off / invoice.
- **Failed recurring:** open declines whose invoice group includes a Recurring payment. This amount is a subset of Declines. The section also shows decline attempts, unique contracts, and invoices that later approved after a retry.
- **Batches:** closed batches from the last `batchLookbackDays`. Cash/check and the MX invoice virtual device are marked as offline tenders (no ACH deposit). Checkout v3 settlement and ACH deposit endpoints have been observed to return no data on TSYS-funded merchants, so the report does not try to match deposits. Confirm deposits with your bank.
- **Upcoming collections:** for each Active contract, scheduled recurring charges from tomorrow through the last day of the month.
- Payments with no customer attached are skipped, except Refund and Return payments, which are always counted.
- A refund recorded as a refunded amount on the original sale, rather than as a separate Return payment, is not counted.
- Customer names, emails, phones, card last-4s, and bank details are stripped as soon as records arrive. The email shows aggregate clinic metrics only.

These rules suit one business's reporting and have been tested against one clinic's MX Merchant totals.
Check them against your own totals before relying on the report. The logic is in `eod_report.py`;
the email layout is in `render.py`.

## Project layout

| File | Purpose |
|---|---|
| `eod_report.py` | MX Merchant calls, the math, sending the email |
| `render.py` | The HTML email layout |
| `test_eod_report.py` | Offline unit tests and a fictional sample-email generator |
| `run.sh` | Scheduler entry point for macOS and Linux. Uses `.venv` if present and logs to `eod.log`. |

## License

[MIT](LICENSE). This project is independent and is not affiliated with or endorsed by
MX Merchant or Priority Technology Holdings.
