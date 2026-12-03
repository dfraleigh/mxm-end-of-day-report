# Setup Guide

This guide takes you from nothing to a scheduled daily email:

1. [Create a Gmail account with an app password](#1-create-a-gmail-account-with-an-app-password)
2. [Get your MX Merchant credentials](#2-get-your-mx-merchant-credentials)
3. [Install Python and the project](#3-install-python-and-the-project)
4. [Configure and test](#4-configure-and-test)
5. [Schedule the report](#5-schedule-the-report)
6. [Troubleshooting](#troubleshooting)

---

## 1. Create a Gmail Account with an App Password

You can use any SMTP server that supports STARTTLS. If you already have one, set
`smtpHost`, `smtpPort`, `user` and `password` in the config and skip this section.
A separate account just for sending reports is a good idea.

> **Note:** App passwords require 2-Step Verification. Google hides the option until it is on.

### Create the account
1. Go to **accounts.google.com/signup**
2. Enter your first and last name, then **Next**
3. Enter birthday and gender, then **Next**
4. Choose **"Create your own Gmail address"** and pick a username, then **Next**
5. Set a strong password, then **Next**
6. Add a recovery phone or email (recommended, can be skipped), then **Next**
7. Review, then **I agree** to the terms

### Turn on 2-Step Verification
1. Go to **myaccount.google.com/security**
2. Under "How you sign in to Google," click **2-Step Verification**, then **Get started**
3. Confirm your password, add a phone number, and verify the code
4. Click **Turn on**

### Generate the app password
1. Go to **myaccount.google.com/apppasswords** (or search "App passwords" in account settings)
2. Confirm your password if prompted
3. Enter an app name such as `mxm-end-of-day-report`, then **Create**
4. Copy the **16-character password**. It is shown only once.
5. Use it as `email.password` in the config, with your full email address as `email.user`

**Worth knowing:**
- App passwords don't work on a Google Workspace account where an admin has disabled them.
- They bypass 2-Step Verification, so treat each one like a real credential. Revoke any you aren't using from the same page.

---

## 2. Get Your MX Merchant Credentials

Each location is its own MX Merchant account and needs three values:
`consumerKey`, `consumerSecret` and `merchantId`.

> **Security:** These are full-access keys into your MX Merchant vault. Treat them like a username
> and password. Don't write them down, share them, or put them anywhere public, such as GitHub.

1. Create a key for each location. In MX Merchant, go to **Settings > Applications/API** and click **Add Application**. Give the keys a name and description you'll remember. This gives you the consumer key and secret.
2. Copy the secret exactly. Secrets often end in `=`, and that character is part of the value. One character wrong or extra gives a 401 error.
3. Look up the merchant ID. This returns the most recent payment, and `merchantId` appears in the result. The account needs at least one payment.

   macOS or Linux:
   ```bash
   curl -s -u 'CONSUMER_KEY:CONSUMER_SECRET' -H 'Accept: application/json' 'https://api.mxmerchant.com/checkout/v3/payment?limit=1' | python3 -m json.tool
   ```
   Windows (PowerShell):
   ```powershell
   curl.exe -s -u "CONSUMER_KEY:CONSUMER_SECRET" -H "Accept: application/json" "https://api.mxmerchant.com/checkout/v3/payment?limit=1"
   ```
4. Confirm the key, secret and ID belong together. A `dba` showing the right business name means they do:
   ```bash
   curl -s -u 'CONSUMER_KEY:CONSUMER_SECRET' -H 'Accept: application/json' 'https://api.mxmerchant.com/checkout/v3/merchant/MERCHANT_ID' | python3 -m json.tool
   ```

These commands put your secret in your shell history. Clear it afterward if the machine is shared.

---

## 3. Install Python and the Project

You need Python 3.9 or newer.

### macOS

#### Install Python
1. Install Homebrew if you don't have it. Paste into Terminal:
   ```bash
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
   ```
2. Install Python:
   ```bash
   brew install python
   ```
3. Verify:
   ```bash
   python3 --version
   ```

#### Install the project
```bash
git clone https://github.com/dfraleigh/mxm-end-of-day-report.git
cd mxm-end-of-day-report
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
Deactivate anytime with `deactivate`.

### Linux

Python 3 is usually already installed. On Debian or Ubuntu you may need:
```bash
sudo apt install python3 python3-venv git
```
Then use the same install commands as macOS.

### Windows

#### Install Python
1. Go to **python.org/downloads** and download the latest Windows installer.
2. Run it. **Check "Add python.exe to PATH"** at the bottom before clicking Install Now.
3. Verify in a new PowerShell window:
   ```powershell
   python --version
   ```

#### Install the project
Install [Git for Windows](https://git-scm.com/download/win), or download the repo as a ZIP from GitHub and unzip it. Then:
```powershell
git clone https://github.com/dfraleigh/mxm-end-of-day-report.git
cd mxm-end-of-day-report
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```
Deactivate with `deactivate`.

> If activation is blocked, run this once:
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
> ```

---

## 4. Configure and Test

1. Copy the example config.

   macOS or Linux:
   ```bash
   cp config.example.json config.json
   chmod 600 config.json
   ```
   Windows:
   ```powershell
   Copy-Item config.example.json config.json
   ```
2. Edit `config.json`. Add one `locations` entry per MX Merchant account and fill in your email details. The [README](../README.md#configuration) explains each field.
3. Preview without sending. On Windows use `.venv\Scripts\python` instead of `.venv/bin/python`:
   ```bash
   .venv/bin/python eod_report.py --dry-run --output preview.html
   ```
   Open `preview.html` in a browser and compare the totals with MX Merchant.
4. Optional: run the offline unit tests (no API keys or email required):
   ```bash
   .venv/bin/python -m unittest test_eod_report.py
   ```
5. Send a real one to confirm email works. Try it with only your own address in `recipients` first:
   ```bash
   .venv/bin/python eod_report.py
   ```

---

## 5. Schedule the Report

The report covers "today" in your configured `timezone`, so schedule it late enough to capture the
day's sales and before midnight in that timezone.

### macOS (cron)
1. Make the runner executable. Run this from the project folder:
   ```bash
   chmod +x run.sh
   ```
2. Open the crontab editor:
   ```bash
   crontab -e
   ```
3. Add a line. This runs weekdays at 6:00 PM. **Use an absolute path.**
   ```bash
   0 18 * * 1-5 /path/to/mxm-end-of-day-report/run.sh
   ```
4. Save and exit. Confirm it's registered:
   ```bash
   crontab -l
   ```

`run.sh` uses the project's `.venv` and appends all output to `eod.log`.

> Cron uses the Mac's own timezone, and a sleeping Mac doesn't run jobs. On recent macOS you may need
> to grant cron **Full Disk Access** in System Settings, Privacy & Security, especially if the project
> is in Documents or Desktop.

### Linux (systemd timer, recommended)

Debian and Ubuntu cron ignores `CRON_TZ`, so on a server set to UTC a cron schedule runs at the wrong
local time and shifts when daylight saving changes. A systemd timer accepts a timezone directly.

1. Make the runner executable. Run this from the project folder:
   ```bash
   chmod +x run.sh
   ```
2. Create the service. Replace `youruser` and the paths:
   ```bash
   sudo tee /etc/systemd/system/mxm-end-of-day-report.service >/dev/null <<'UNIT'
   [Unit]
   Description=MX Merchant End of Day email

   [Service]
   Type=oneshot
   User=youruser
   WorkingDirectory=/path/to/mxm-end-of-day-report
   ExecStart=/path/to/mxm-end-of-day-report/run.sh
   UNIT
   ```
3. Create the timer. This runs weekdays at 6:00 PM Chicago time:
   ```bash
   sudo tee /etc/systemd/system/mxm-end-of-day-report.timer >/dev/null <<'UNIT'
   [Unit]
   Description=MX Merchant End of Day email schedule

   [Timer]
   OnCalendar=Mon..Fri *-*-* 18:00:00 America/Chicago

   [Install]
   WantedBy=timers.target
   UNIT
   ```
4. Turn it on:
   ```bash
   sudo systemctl daemon-reload && sudo systemctl enable --now mxm-end-of-day-report.timer
   ```
5. Confirm the next run time:
   ```bash
   systemctl list-timers mxm-end-of-day-report.timer
   ```

### Windows (Task Scheduler)
1. Open **Task Scheduler**, then **Create Basic Task**
2. Name it, set the trigger (for example Weekly, weekdays, 6:00 PM), then **Next**
3. Action: **Start a program**
4. Fill in:
   - **Program/script:** `cmd.exe`
   - **Add arguments:** `/c .venv\Scripts\python.exe eod_report.py >> eod.log 2>&1`
   - **Start in:** `C:\path\to\mxm-end-of-day-report`
5. Finish. Right-click the task and choose **Run** to test it, then check `eod.log`.

> **Tip:** "Start in" must be the project folder, because that's where `config.json` is found. To run
> whether or not you're logged in, check that box in the task's properties. It will ask for your password.

### Cron quick reference

Format is `minute hour day month weekday`.

| Schedule | Expression |
|---|---|
| Every day at 6:00 PM | `0 18 * * *` |
| Weekdays at 6:00 PM | `0 18 * * 1-5` |
| Mon, Wed, Fri at 5:30 PM | `30 17 * * 1,3,5` |

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `401` or `Invalid signature` for one location | The key or secret is wrong. Check the secret for a missing or extra trailing `=`. |
| Email arrives at the wrong time | The scheduler is using a different timezone from `timezone` in the config. See section 5. |
| Totals cover only part of the day | The job ran too early in the day. |
| `Username and Password not accepted` from Gmail | Use an app password, not the account password, and confirm 2-Step Verification is on. |
| Email goes to the wrong people | The scheduled machine has a different `config.json`. Check `recipients` there. |
| Nothing happens on schedule | Check `eod.log`. If it has no new entry, the scheduler didn't run the job. |
