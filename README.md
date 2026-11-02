# mxm-end-of-day-report

A small Python script that emails one consolidated End of Day sales report across multiple
[MX Merchant](https://www.mxmerchant.com/) accounts. It needs nothing but MX Merchant API
keys and an SMTP login: no database, no web server.

Each run pulls payments live from every location and sends one HTML email with:

- Headline numbers for the day
- Day, Week (Sun-Sat) and Month tables, one row per location plus an "All clinics" total
- Revenue, Refunds, Net and Declines columns

If one location's API call fails, its row shows the error and the rest of the email still goes out.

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
.venv/bin/python eod_report.py --dry-run > preview.html
```

New to Python, Gmail app passwords or scheduling, or on Windows? Follow
[docs/SETUP.md](docs/SETUP.md), which covers everything step by step.

## Usage

```bash
python eod_report.py                       # today, send the email
python eod_report.py --date 2026-10-19     # a specific day
python eod_report.py --dry-run             # print the HTML, send nothing
python eod_report.py --config other.json   # use a different config file
```

## Configuration

| Field | Meaning |
|---|---|
| `reportName` | Report title. The date is appended, and it is also the email subject. |
| `brand` | Small label above the title. Optional. |
| `timezone` | IANA timezone that defines "today" and the day boundaries. |
| `locations` | One entry per MX Merchant account: `name`, `merchantId`, `consumerKey`, `consumerSecret`. |
| `email.user`, `email.password` | SMTP login. For Gmail, use an app password. |
| `email.smtpHost`, `email.smtpPort` | Any SMTP server that supports STARTTLS. Defaults to Gmail on port 587. |
| `email.sender` | The From line. |
| `email.recipients` | List of addresses. All go on the To line of one email. |

`config.json` holds live credentials and is ignored by git. Never commit it. MX Merchant keys are full-access keys into your vault, so treat them like a username and password.

## How the numbers work

- **Windows:** local midnight to 23:59:59 in `timezone`. Week starts on Sunday, and week and month run through the report date.
- **Revenue:** sum of Sale payments with status Approved or Settled.
- **Refunds:** sum of Return and Refund payments with status Approved or Settled.
- **Net:** Revenue minus Refunds. Declines are not included.
- **Declines:** invoices with no approved amount that are not voided, not a return, and not API-sourced. Each counts once, at the amount of its first attempt.
- Payments with no customer attached are skipped.
- A refund recorded as a refunded amount on the original sale, rather than as a separate Return payment, is not counted.

These rules suit one business's reporting. Check them against your own MX Merchant totals
before relying on the report. The logic is all in `summarize()` in `eod_report.py`.

## Project layout

| File | Purpose |
|---|---|
| `eod_report.py` | MX Merchant calls, the math, sending the email |
| `render.py` | The HTML email layout |
| `run.sh` | Scheduler entry point for macOS and Linux. Uses `.venv` if present and logs to `eod.log`. |

## License

[MIT](LICENSE). This project is independent and is not affiliated with or endorsed by
MX Merchant or Priority Technology Holdings.
