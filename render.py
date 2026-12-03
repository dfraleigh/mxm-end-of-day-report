"""Email layout for the expanded MX Merchant End of Day dashboard.

Presentation only. Everything is inline-styled so it survives Outlook and Gmail
stripping <style> tags. All numbers are pre-aggregated in eod_report.py; no
customer, patient, or cardholder PII is ever accepted or rendered here.
"""
import html
import socket
from datetime import datetime, timedelta, timezone

_C = {
    "navy": "#1a3a5c", "navy2": "#2d5f8a", "orange": "#e85d26", "green": "#166534",
    "amber": "#b45309", "amber_bg": "#fef3c7", "amber_border": "#f59e0b",
    "bg": "#f4f6f8", "card": "#ffffff", "border": "#e5e7eb", "rule": "#f1f5f9",
    "text": "#0f172a", "muted": "#64748b", "muted2": "#9ca3af", "neg": "#b91c1c",
    "tint": "#eef2f7", "th": "#f8fafc",
}
_FONT = ("-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, "
         "Helvetica, Arial, sans-serif")
_BASE_CSS = f"""
  body {{ margin:0; padding:0; background:{_C['bg']};
          font-family:{_FONT}; color:{_C['text']}; }}
  table {{ border-collapse:collapse; }}
  td.data-row:nth-of-type(even) {{ background:{_C['rule']}; }}
  a    {{ color:{_C['navy2']}; }}
"""

# Rollup order + section labels, keyed by eod_report's window names.
_ROLLUPS = [("Day", "Day"), ("Week to date", "Week (Sun-Sat)"), ("Month to date", "Month")]


# ── shell ───────────────────────────────────────────────────────────────

def _shell(*, title, scope_label, inner, kpi_strip, tz, brand, watermark=None):
    now = datetime.now(tz)
    generated = f"{now:%b %d, %Y · %I:%M %p} {now.strftime('%Z')}".strip()
    try:
        host = (socket.gethostname() or "").split(".", 1)[0]
    except Exception:
        host = ""
    host_line = f'<br><span style="opacity:0.75;">host {html.escape(host)}</span>' if host else ""
    watermark_band = ""
    if watermark:
        wm = html.escape(watermark)
        watermark_band = f"""
        <tr><td style="padding:10px 28px;background:{_C['amber_bg']};
                       border-bottom:2px solid {_C['amber_border']};
                       color:{_C['amber']};font-size:12px;font-weight:700;
                       letter-spacing:0.12em;text-transform:uppercase;
                       text-align:center;font-family:{_FONT};">
          {wm} &mdash; OFFLINE MOCKED PREVIEW (NOT LIVE CLINIC DATA) &mdash; {wm}
        </td></tr>
        """
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <style>{_BASE_CSS}</style>
</head>
<body style="margin:0;padding:0;background:{_C['bg']};font-family:{_FONT};color:{_C['text']};">
  <table role="presentation" cellspacing="0" cellpadding="0" border="0"
         width="100%" style="background:{_C['bg']};">
    <tr><td align="center" style="padding:0;">
      <table role="presentation" cellspacing="0" cellpadding="0" border="0"
             width="800" style="max-width:800px;width:100%;background:{_C['bg']};">

        <!-- Header band -->
        <tr><td style="padding:0;">
          <table role="presentation" cellspacing="0" cellpadding="0" border="0"
                 width="100%" style="background:{_C['navy']};">
            <tr>
              <td style="padding:22px 28px 22px 28px;vertical-align:top;">
                <div style="color:#ffffff;font-size:10px;letter-spacing:0.16em;
                            text-transform:uppercase;font-weight:700;
                            opacity:0.65;font-family:{_FONT};">
                  {html.escape(brand)}
                </div>
                <div style="color:#ffffff;font-size:22px;font-weight:600;
                            letter-spacing:-0.01em;margin-top:6px;
                            line-height:1.2;font-family:{_FONT};">
                  {html.escape(title)}
                </div>
                <div style="color:#ffffff;font-size:13px;margin-top:4px;
                            opacity:0.82;font-family:{_FONT};">
                  {html.escape(scope_label)}
                </div>
              </td>
              <td align="right" valign="top"
                  style="padding:22px 28px 22px 28px;color:#ffffff;
                         font-size:11px;opacity:0.65;white-space:nowrap;
                         font-family:{_FONT};">
                Generated<br>{html.escape(generated)}{host_line}
              </td>
            </tr>
            <tr><td colspan="2" style="height:3px;background:{_C['orange']};
                     font-size:0;line-height:0;">&nbsp;</td></tr>
          </table>
        </td></tr>
        {watermark_band}

        <!-- Content -->
        <tr><td style="padding:24px 28px 16px 28px;">
          {kpi_strip}
          {inner}
        </td></tr>

        <!-- Footer band -->
        <tr><td style="padding:0;">
          <table role="presentation" cellspacing="0" cellpadding="0" border="0"
                 width="100%" style="background:#ffffff;
                                     border-top:1px solid {_C['border']};">
            <tr><td style="padding:14px 28px;color:{_C['muted']};
                          font-size:11px;font-family:{_FONT};">
              Generated by mxm-end-of-day-report from live MX Merchant data.<br>
              Recipients &amp; locations are set in config.json. Aggregate clinic metrics only &mdash; no patient or cardholder PII.
            </td></tr>
          </table>
        </td></tr>

      </table>
    </td></tr>
  </table>
</body>
</html>"""


# ── building blocks ─────────────────────────────────────────────────────

def _section_label(text):
    return f"""
      <table role="presentation" cellspacing="0" cellpadding="0" border="0"
             style="margin:22px 0 10px 0;">
        <tr>
          <td style="background:{_C['orange']};width:3px;border-radius:2px;
                     font-size:0;line-height:0;">&nbsp;</td>
          <td style="padding-left:10px;color:{_C['navy']};font-size:11px;
                     letter-spacing:0.10em;text-transform:uppercase;
                     font-weight:700;font-family:{_FONT};">
            {html.escape(text)}
          </td>
        </tr>
      </table>
    """


def _sub_label(text):
    return (f'<div style="color:{_C["navy"]};font-size:12px;font-weight:700;'
            f'margin:12px 0 4px 0;font-family:{_FONT};">{html.escape(text)}</div>')


def _kpi_strip(items):
    width_pct = 100 / len(items)
    cells = []
    for i, (label, value, *rest) in enumerate(items):
        color = rest[0] if rest else _C["navy"]
        if i > 0:
            cells.append('<td style="width:10px;font-size:0;line-height:0;">&nbsp;</td>')
        cells.append(
            f'<td valign="top" style="width:{width_pct:.2f}%;'
            f'background:{_C["card"]};border:1px solid {_C["border"]};'
            f'border-radius:8px;padding:14px 16px;">'
            f'  <div style="color:{_C["muted"]};font-size:10px;'
            f'             letter-spacing:0.10em;text-transform:uppercase;'
            f'             font-weight:600;font-family:{_FONT};">'
            f'    {html.escape(label)}</div>'
            f'  <div style="color:{color};font-size:21px;font-weight:700;'
            f'             letter-spacing:-0.01em;margin-top:6px;'
            f'             white-space:nowrap;font-family:{_FONT};">'
            f'    {value}</div>'
            f'</td>')
    return (f'<table role="presentation" cellspacing="0" cellpadding="0" '
            f'border="0" width="100%" style="margin:4px 0 8px 0;">'
            f'<tr>{"".join(cells)}</tr></table>')


def _th(label, align="left"):
    text_align = "right" if align == "num" else "left"
    return (f'<th style="background:{_C["th"]};color:{_C["muted"]};'
            f'font-size:10px;letter-spacing:0.08em;text-transform:uppercase;'
            f'font-weight:700;text-align:{text_align};padding:9px 10px;'
            f'border-bottom:1px solid {_C["border"]};white-space:nowrap;'
            f'font-family:{_FONT};">{html.escape(label)}</th>')


def _td(content, *, num=False, muted=False, neg=False, ok=False, warn=False, bold=False, colspan=1):
    if neg:
        color = _C["neg"]
    elif ok:
        color = _C["green"]
    elif warn:
        color = _C["amber"]
    elif muted:
        color = _C["muted2"]
    else:
        color = _C["text"]
    weight = "600" if bold else "400"
    align = "right" if num else "left"
    extra = "white-space:nowrap;font-variant-numeric:tabular-nums;" if num else ""
    span = f' colspan="{colspan}"' if colspan > 1 else ""
    return (f'<td{span} style="padding:7px 10px;border-bottom:1px solid {_C["rule"]};'
            f'background:{_C["card"]};color:{color};font-weight:{weight};text-align:{align};'
            f'font-size:12px;font-family:{_FONT};{extra}'
            f'vertical-align:top;">{content}</td>')


def _td_total(content, *, num=False, neg=False, colspan=1):
    color = _C["neg"] if neg else _C["navy"]
    align = "right" if num else "left"
    extra = "white-space:nowrap;font-variant-numeric:tabular-nums;" if num else ""
    span = f' colspan="{colspan}"' if colspan > 1 else ""
    return (f'<td{span} style="padding:9px 10px;background:{_C["tint"]};'
            f'border-top:2px solid {_C["navy"]};color:{color};'
            f'font-weight:700;text-align:{align};font-size:12px;'
            f'font-family:{_FONT};{extra}">{content}</td>')


def _data_table(headers, body_rows, total_row=""):
    head = "".join(_th(label, align) for label, align in headers)
    return (f'<table role="presentation" cellspacing="0" cellpadding="0" '
            f'border="0" width="100%" style="border-collapse:collapse;'
            f'margin:4px 0 0 0;border:1px solid {_C["border"]};">'
            f'<thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(body_rows)}{total_row}</tbody>'
            f'</table>')


def _note(text):
    return (f'<div style="color:{_C["muted"]};font-size:11px;'
            f'margin:6px 0 2px 0;font-family:{_FONT};">'
            f'{html.escape(text)}</div>')


def _money(v):
    val = float(v)
    if abs(val) < 0.005:
        val = 0.0
    return f"${val:,.2f}"


def _pct(part, whole):
    if whole <= 0:
        return "0.0%"
    return f"{(part / whole) * 100:.1f}%"


# ── Section 1: Day / Week / Month EOD layout ────────────────────────────

def _measures(vals):
    """eod_report.summarize output -> (revenue, refunds magnitude, net, declines)."""
    return vals["Sale"], -(vals["Return"] + vals["Refund"]), vals["Total"], vals["Open Declines"]


def _clinic_row(name, vals, *, is_total=False):
    rev, ref, net, dec = _measures(vals)
    name = html.escape(name)
    if is_total:
        return "<tr>" + "".join([
            _td_total(name),
            _td_total(_money(rev), num=True),
            _td_total(_money(-ref), num=True, neg=(ref > 0)),
            _td_total(_money(net), num=True, neg=(net < 0)),
            _td_total(_money(dec), num=True),
        ]) + "</tr>"
    return "<tr>" + "".join([
        _td(name, bold=True),
        _td(_money(rev), num=True),
        _td(_money(-ref), num=True, neg=(ref > 0)),
        _td(_money(net), num=True, neg=(net < 0), bold=True),
        _td(_money(dec), num=True, muted=True),
    ]) + "</tr>"


def _range_note(window, tz):
    """The window as local ISO start -> exclusive end."""
    start, end = (datetime.strptime(x, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).astimezone(tz)
                  for x in window)
    return f"{start.isoformat()} → {(end + timedelta(seconds=1)).isoformat()}"


def _rollup_table(label, period, window, results, overall, tz, multi_loc):
    body = []
    for r in results:
        if "error" in r:
            body.append("<tr>" + _td(html.escape(r["name"]), bold=True)
                        + _td(f"MXM error: {html.escape(r['error'])}", neg=True, colspan=4) + "</tr>")
        else:
            body.append(_clinic_row(r["name"], r["rows"][period]))
    total_row = _clinic_row("All clinics", overall[period], is_total=True) if multi_loc else ""
    inner = _data_table(
        headers=[("Clinic", "left"), ("Revenue", "num"), ("Refunds", "num"),
                 ("Net", "num"), ("Declines", "num")],
        body_rows=body,
        total_row=total_row)
    return _section_label(label) + _note(_range_note(window, tz)) + inner


# ── Section 2: Revenue Split (Recurring vs One-Off / Invoices) ──────────

def _revenue_split_section(results, multi_loc):
    out = [_section_label("Revenue Mix · Recurring Contracts vs. One-Off & Invoices")]
    out.append(_note("Approved/settled Sale revenue split by MX Merchant payment source (Recurring vs. Invoice, QuickPay, Terminal, etc.)."))

    for r in results:
        if multi_loc:
            out.append(_sub_label(r["name"]))
        if "error" in r or not r.get("revenue_split"):
            err = r.get("error", "unavailable")
            out.append(_data_table(
                headers=[("Period", "left"), ("Status", "left")],
                body_rows=["<tr>" + _td("Revenue Mix", bold=True) + _td(f"unavailable ({html.escape(str(err))})", neg=True) + "</tr>"]
            ))
            continue

        split_by_period = r["revenue_split"]
        body = []
        for period, label in _ROLLUPS:
            sp = split_by_period.get(period)
            if not sp:
                continue
            tot = sp["total_revenue"]
            rec = sp["recurring_amount"]
            one = sp["one_off_amount"]
            body.append("<tr>" + "".join([
                _td(html.escape(label), bold=True),
                _td(_money(rec), num=True, bold=True),
                _td(_pct(rec, tot), num=True, muted=(tot <= 0)),
                _td(_money(one), num=True),
                _td(_pct(one, tot), num=True, muted=(tot <= 0)),
                _td(_money(tot), num=True, bold=True),
            ]) + "</tr>")

        out.append(_data_table(
            headers=[("Period", "left"), ("Recurring ($)", "num"), ("Recurring %", "num"),
                     ("One-Off / Inv ($)", "num"), ("One-Off %", "num"), ("Total Revenue", "num")],
            body_rows=body,
        ))
        mtd_sources = (split_by_period.get("Month to date") or {}).get("by_source") or {}
        if mtd_sources:
            parts = [f"{src} {_money(amt)}"
                     for src, amt in sorted(mtd_sources.items(), key=lambda kv: (-kv[1], kv[0]))
                     if amt > 0]
            if parts:
                out.append(_note("Month by source: " + " · ".join(parts)))
    return "".join(out)


# ── Section 3: Failed Recurring Payments ────────────────────────────────

def _failed_recurring_section(results, multi_loc):
    out = [_section_label("Failed Recurring Payments")]
    out.append(_note(
        "Open figures (headline) use the same invoice-group rules as the Declines KPI. "
        "Attempts count every declined Recurring payment, including retries. "
        "Recovered after retry = Recurring declines on invoices that later settled."
    ))

    for r in results:
        if multi_loc:
            out.append(_sub_label(r["name"]))
        if "error" in r or not r.get("failed_recurring"):
            err = r.get("error", "unavailable")
            out.append(_data_table(
                headers=[("Period", "left"), ("Status", "left")],
                body_rows=["<tr>" + _td("Failed Recurring", bold=True) + _td(f"unavailable ({html.escape(str(err))})", neg=True) + "</tr>"]
            ))
            continue

        fr_by_period = r["failed_recurring"]
        body = []
        for period, label in _ROLLUPS:
            fr = fr_by_period.get(period) or {}
            open_cnt = fr.get("open_count", fr.get("count", 0))
            open_amt = fr.get("open_amount", fr.get("amount", 0.0))
            attempts = fr.get("attempts", open_cnt)
            attempts_amt = fr.get("attempts_amount", open_amt)
            recovered_n = fr.get("recovered_invoices", 0)
            recovered_amt = fr.get("recovered_amount", 0.0)
            open_cell = f"{open_cnt} / {_money(open_amt)}"
            att_cell = f"{attempts} / {_money(attempts_amt)}"
            rec_cell = f"{recovered_n} / {_money(recovered_amt)}"
            body.append("<tr>" + "".join([
                _td(html.escape(label), bold=True),
                _td(open_cell, num=True, neg=(open_cnt > 0), muted=(open_cnt == 0), bold=(open_cnt > 0)),
                _td(att_cell, num=True, muted=(attempts == 0)),
                _td(rec_cell, num=True, ok=(recovered_n > 0), muted=(recovered_n == 0)),
            ]) + "</tr>")
        out.append(_data_table(
            headers=[("Period", "left"), ("Open Declines (# / $)", "num"),
                     ("Attempts (# / $)", "num"), ("Recovered after retry (# / $)", "num")],
            body_rows=body,
        ))
    return "".join(out)


# ── Section 4: Batch & Deposit Reconciliation (Last 7 Days) ─────────────

def _batch_reconciliation_section(results, multi_loc):
    out = [_section_label("Batch & Deposit Reconciliation · Last 7 Days")]
    for r in results:
        if multi_loc:
            out.append(_sub_label(r["name"]))
        rec = r.get("reconciliation")
        if not rec or rec.get("batches_error"):
            err = (rec or {}).get("batches_error") or r.get("error") or "unavailable"
            out.append(_data_table(
                headers=[("Batch Reconciliation", "left"), ("Status", "left")],
                body_rows=["<tr>" + _td("Closed Batches (7d)", bold=True)
                           + _td(f"unavailable ({html.escape(str(err))})", neg=True) + "</tr>"]
            ))
            continue

        batches = rec["batches"]
        batch_net = sum(b["net_amount"] for b in batches)
        unmatched = rec.get("unmatched_count", 0)
        deposit_note = rec.get("deposit_status_note") or (
            "Deposit data is not available from the MX Checkout API. Confirm deposits with your bank."
        )
        flag_txt = f"{unmatched} unmatched batch(es)" if unmatched else "Check bank"
        out.append(_note(
            f"7d Closed Batches: {len(batches)} ({_money(batch_net)}). {deposit_note}"
        ))

        if not batches:
            out.append(_data_table(
                headers=[("Closed Date", "left"), ("Batch #", "left"), ("Tender / Device", "left"),
                         ("Sales", "num"), ("Refunds", "num"), ("Net", "num"), ("Deposit Match", "left")],
                body_rows=["<tr>" + _td("No closed batches in the last 7 days.", muted=True, colspan=7) + "</tr>"]
            ))
            continue

        body = []
        tot_sales_cnt = tot_ref_cnt = 0
        tot_sales_amt = tot_ref_amt = tot_net = 0.0
        for b in batches:
            tot_sales_cnt += b["sale_count"]
            tot_sales_amt += b["sale_amount"]
            tot_ref_cnt += b["return_count"]
            tot_ref_amt += b["return_amount"]
            tot_net += b["net_amount"]

            tender_dev = b["tender_type"] or "Card"
            if b.get("device"):
                tender_dev = f"{tender_dev} · {b['device']}"
            sales_cell = f"{b['sale_count']} / {_money(b['sale_amount'])}"
            ref_val = -abs(b["return_amount"]) if b["return_amount"] else 0.0
            ref_cell = f"{b['return_count']} / {_money(ref_val)}"

            st = b["match_status"]
            st_level = b["match_level"]  # "ok", "warn", "neg", "muted"
            body.append("<tr>" + "".join([
                _td(html.escape(b["closed_date"])),
                _td(html.escape(b["reference"] or str(b["id"])), bold=True),
                _td(html.escape(tender_dev), muted=True),
                _td(sales_cell, num=True),
                _td(ref_cell, num=True, neg=(b["return_amount"] > 0), muted=(b["return_amount"] == 0)),
                _td(_money(b["net_amount"]), num=True, neg=(b["net_amount"] < 0), bold=True),
                _td(html.escape(st),
                    ok=(st_level == "ok"),
                    warn=(st_level == "warn"),
                    neg=(st_level == "neg"),
                    muted=(st_level == "muted"),
                    bold=(st_level in ("neg", "ok"))),
            ]) + "</tr>")

        tot_ref_display = -abs(tot_ref_amt) if tot_ref_amt else 0.0
        total_row = "<tr>" + "".join([
            _td_total("7-Day Total", colspan=3),
            _td_total(f"{tot_sales_cnt} / {_money(tot_sales_amt)}", num=True),
            _td_total(f"{tot_ref_cnt} / {_money(tot_ref_display)}", num=True, neg=(tot_ref_amt > 0)),
            _td_total(_money(tot_net), num=True, neg=(tot_net < 0)),
            _td_total(html.escape(flag_txt), neg=(unmatched > 0)),
        ]) + "</tr>"

        out.append(_data_table(
            headers=[("Closed Date", "left"), ("Batch #", "left"), ("Tender / Device", "left"),
                     ("Sales (# / $)", "num"), ("Refunds (# / $)", "num"), ("Net", "num"),
                     ("Deposit Status", "left")],
            body_rows=body,
            total_row=total_row,
        ))
    return "".join(out)


# ── Section 5: Recurring Billing Health ─────────────────────────────────

def _recurring_health_section(results, multi_loc):
    out = [_section_label("Recurring Billing Health")]
    for r in results:
        if multi_loc:
            out.append(_sub_label(r["name"]))
        health = r.get("recurring_health")
        if not health:
            out.append(_data_table(
                headers=[("Metric", "left"), ("Value", "num"), ("Notes", "left")],
                body_rows=["<tr>" + _td("Recurring Billing Health", bold=True)
                           + _td("unavailable", neg=True, num=True)
                           + _td("Location fetch failed.", muted=True) + "</tr>"]
            ))
            continue

        contracts = health.get("contracts") or {}
        cards = health.get("expiring_cards") or {}
        body = []

        if contracts.get("available"):
            first_only = contracts.get("first_only_count", 0)
            proj_note = (
                "Scheduled recurring charges from tomorrow through month end, including repeat "
                "runs (e.g. a 4-week plan repeats every 28 days; yearly plans bill once a year)."
            )
            if first_only:
                proj_note += f" First occurrence only for {first_only} contract(s) with unrecognized interval."
            body.append("<tr>" + "".join([
                _td("Active Contracts", bold=True),
                _td(str(contracts["active_count"]), num=True, bold=True),
                _td("Contracts with status = Active", muted=True),
            ]) + "</tr>")
            from datetime import date as _date
            _ws = _date.fromisoformat(contracts["expected_window_start"])
            _we = _date.fromisoformat(contracts["expected_window_end"])
            if _ws <= _we:
                _lbl = f"Upcoming Collections ({_ws.strftime('%b')} {_ws.day}\u2013{_we.strftime('%b')} {_we.day})"
                _note = proj_note
            else:
                _lbl = "Upcoming Collections (Rest of Month)"
                _note = "Month ends today; no collections remain this month."
            body.append("<tr>" + "".join([
                _td(_lbl, bold=True),
                _td(_money(contracts["expected_rest_of_month"]), num=True, bold=True),
                _td(html.escape(_note), muted=True),
            ]) + "</tr>")
            declined_n = contracts.get("declined_payment_count", 0)
            body.append("<tr>" + "".join([
                _td("Active with a Declined Payment", bold=True),
                _td(str(declined_n), num=True, warn=(declined_n > 0), muted=(declined_n == 0)),
                _td("Active contracts with hasDeclinedPayment = true", muted=True),
            ]) + "</tr>")
            stale_n = contracts.get("no_payment_45d", 0)
            never_n = contracts.get("no_payment_45d_never", 0)
            stale_note = "No payment within one billing cycle + 14 days (e.g. 4-week plans: 42 days; yearly plans: 379 days)"
            if never_n:
                stale_note += f" (includes {never_n} never paid since start)"
            body.append("<tr>" + "".join([
                _td("Active but Behind on Payment", bold=True),
                _td(str(stale_n), num=True, warn=(stale_n > 0), muted=(stale_n == 0)),
                _td(html.escape(stale_note), muted=True),
            ]) + "</tr>")
        else:
            reason = contracts.get("reason") or "MXM Checkout API v3 has no list-contracts / forecast endpoint"
            body.append("<tr>" + "".join([
                _td("Active Contracts", bold=True),
                _td("unavailable", num=True, muted=True),
                _td(html.escape(reason), muted=True),
            ]) + "</tr>")
            body.append("<tr>" + "".join([
                _td("Upcoming Collections (Rest of Month)", bold=True),
                _td("unavailable", num=True, muted=True),
                _td("View Receivable Forecast in MX Merchant Portal → Reports → Invoice", muted=True),
            ]) + "</tr>")

        if cards.get("available"):
            c30 = cards["expiring_30"]
            c30_contract = cards.get("expiring_30_contract", 0)
            c60 = cards["expiring_60"]
            c60_contract = cards.get("expiring_60_contract", 0)
            body.append("<tr>" + "".join([
                _td("Stored Cards Expiring (Next 30 Days)", bold=True),
                _td(str(c30), num=True, warn=(c30 > 0), bold=(c30 > 0)),
                _td(f"{c30_contract} linked to recurring contract(s)" if c30 else "None expiring in next 30 days",
                    muted=(c30 == 0)),
            ]) + "</tr>")
            body.append("<tr>" + "".join([
                _td("Stored Cards Expiring (Next 60 Days)", bold=True),
                _td(str(c60), num=True, warn=(c60 > 0), bold=(c60 > 0)),
                _td(f"{c60_contract} linked to recurring contract(s)" if c60 else "None expiring in next 60 days",
                    muted=(c60 == 0)),
            ]) + "</tr>")
        else:
            c_reason = cards.get("reason") or "Card expiration report unavailable"
            body.append("<tr>" + "".join([
                _td("Stored Cards Expiring (Next 30 / 60 Days)", bold=True),
                _td("unavailable", num=True, neg=True),
                _td(html.escape(c_reason), muted=True),
            ]) + "</tr>")

        out.append(_data_table(
            headers=[("Metric", "left"), ("Count / Amount", "num"), ("Details", "left")],
            body_rows=body,
        ))
    return "".join(out)


# ── public render entrypoint ────────────────────────────────────────────

def render(title, report_date, tz, windows, results, overall, elapsed, api_calls,
           brand="Reports", watermark=None):
    multi_loc = len(results) > 1
    rev, ref, net, dec = _measures(overall["Day"])
    _, _, month_net, _ = _measures(overall["Month to date"])

    if multi_loc:
        kpi_items = [
            ("Day revenue", _money(rev)),
            ("Day refunds", _money(ref), _C["neg"] if ref else _C["navy"]),
            ("Day net", _money(net), _C["orange"]),
            ("Declines", _money(dec), _C["muted"]),
            ("All clinics net", _money(net), _C["green"]),
        ]
        scope_label = report_date.strftime("%b %d, %Y")
    else:
        clinic_name = results[0]["name"] if results else "Clinic"
        kpi_items = [
            ("Day revenue", _money(rev)),
            ("Day refunds", _money(ref), _C["neg"] if ref else _C["navy"]),
            ("Day net", _money(net), _C["orange"]),
            ("Day declines", _money(dec), _C["muted"]),
            ("Month net", _money(month_net), _C["green"]),
        ]
        scope_label = f"{report_date:%b %d, %Y} · {clinic_name}"

    kpi = _kpi_strip(kpi_items)

    sections = [
        _rollup_table(label, period, windows[period], results, overall, tz, multi_loc)
        for period, label in _ROLLUPS if period in windows
    ]
    sections.append(_revenue_split_section(results, multi_loc))
    sections.append(_failed_recurring_section(results, multi_loc))
    sections.append(_batch_reconciliation_section(results, multi_loc))
    sections.append(_recurring_health_section(results, multi_loc))

    footer = _note(f"timezone {tz} · live MXM pull: {api_calls} API calls in {elapsed}s")
    return _shell(
        title=title,
        scope_label=scope_label,
        kpi_strip=kpi,
        inner="".join(sections) + footer,
        tz=tz,
        brand=brand,
        watermark=watermark,
    )
