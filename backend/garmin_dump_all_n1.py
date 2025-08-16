#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
garmin_dump_all.py — discover & dump Garmin Connect data with live progress.

New:
- Per-method progress bars (uses tqdm if installed; falls back to simple prints).
- --only / --skip filters (regex/glob).
- --rate-sleep to tune throttling between calls.
- progress.jsonl event log (tail -f friendly).
- Graceful Ctrl-C with partial results persisted.

Usage examples:
  python garmin_dump_all.py --out ./garmin_out --page-size 100 --max-pages 10
  python garmin_dump_all.py --only 'get_(steps|sleep|stress)_data' --days 14
  python garmin_dump_all.py --skip '^get_(badge|gear)' --rate-sleep 0.05
"""

import os
import re
import sys
import json
import time
import getpass
import argparse
import inspect
import signal
from datetime import date, timedelta, datetime, timezone
from typing import Any, Optional

# Optional pretty progress
try:
    from tqdm import tqdm  # type: ignore
except Exception:
    tqdm = None

from dateutil.parser import isoparse
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from garminconnect import (
    Garmin,
    GarminConnectConnectionError,
    GarminConnectTooManyRequestsError,
    GarminConnectAuthenticationError,
)

try:
    import pyotp
except Exception:
    pyotp = None

# --------------- IO & misc helpers ---------------

def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)

def iso(d: date) -> str:
    return d.strftime("%Y-%m-%d")

def parse_date(s: str) -> date:
    return isoparse(s).date()

def daterange(start: date, end: date):
    cur = start
    while cur <= end:
        yield cur
        cur += timedelta(days=1)

def write_json(path: str, obj: Any):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)

def append_event(log_path: str, event: dict):
    event["ts"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")

def prompt_date_range_interactive(default_days: int = 14) -> tuple[date, date]:
    print("\n=== Date Range ===")
    print("Enter dates as YYYY-MM-DD. Press Enter to accept defaults.")
    today = date.today()
    default_start = today - timedelta(days=default_days - 1)

    raw_start = input(f"Start date [{default_start}]: ").strip()
    raw_end = input(f"End date   [{today}]: ").strip()

    if not raw_start and not raw_end:
        raw_days = input(f"Or type number of days (default {default_days}): ").strip()
        if raw_days.isdigit() and int(raw_days) > 0:
            d = int(raw_days)
            return today - timedelta(days=d - 1), today
        return default_start, today

    start_d = parse_date(raw_start) if raw_start else default_start
    end_d = parse_date(raw_end) if raw_end else today
    if start_d > end_d:
        print(f"(Note) Start date {start_d} is after end date {end_d}. Swapping.")
        start_d, end_d = end_d, start_d
    return start_d, end_d

# --------------- Auth ---------------

@retry(
    reraise=True,
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type((GarminConnectConnectionError, GarminConnectTooManyRequestsError)),
)
def login(email: str, password: str, totp_secret: Optional[str]):
    client = Garmin(email, password)
    try:
        client.login()
        return client
    except GarminConnectAuthenticationError as e:
        msg = str(e).lower()
        needs_2fa = ("2fa" in msg) or ("two-factor" in msg) or ("multi factor" in msg) or ("authentication code" in msg)
        if not needs_2fa:
            raise
        if totp_secret and pyotp:
            code = pyotp.TOTP(totp_secret).now()
        else:
            print("Two-factor code required.", file=sys.stderr)
            code = input("Enter Garmin 2FA code: ").strip()
        try:
            client.login(code)
            return client
        except TypeError:
            client._two_factor_code = code  # compatibility for older lib
            client.login()
            return client

# --------------- Strategy detection ---------------

DATE_PARAM_CANDIDATES = {"date", "on", "day", "cdate", "fordate"}
START_DATE_CANDS = {"startdate", "start_date", "from", "begin", "begin_date", "start"}
END_DATE_CANDS   = {"enddate", "end_date", "to", "until", "finish", "finish_date", "end"}
PAGINATION_START = {"start", "offset", "index", "page", "pageindex"}
PAGINATION_LIMIT = {"limit", "page_size", "pagesize", "count", "max_results", "pages", "end"}

def norm(s: str) -> str:
    return s.replace("-", "").replace("_", "").lower()

def is_activity_id_param(pname: str) -> bool:
    s = norm(pname)
    return ("activity" in s and "id" in s) or s in {"activityid", "id"}

def is_device_id_param(pname: str) -> bool:
    s = norm(pname)
    return s in {"deviceid", "device_id"}

def detect_strategy(sig: inspect.Signature):
    params = [p for p in sig.parameters.values()
              if p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)]
    if not params:
        return ("noargs", None)

    req = [p for p in params if p.default is p.empty]
    names_norm = {norm(p.name) for p in params}

    # Activity-ID
    if any(is_activity_id_param(p.name) for p in params):
        if not req or any(is_activity_id_param(p.name) for p in req):
            for p in (req + params):
                if is_activity_id_param(p.name):
                    return ("by_activity_id", {"param": p.name})
        return ("skip", "requires non-derivable ids")

    # Device-ID
    if any(is_device_id_param(p.name) for p in params):
        if not req or any(is_device_id_param(p.name) for p in req):
            for p in (req + params):
                if is_device_id_param(p.name):
                    return ("by_device_id", {"param": p.name})
        return ("skip", "requires non-derivable device ids")

    # Pagination
    if names_norm & PAGINATION_START and names_norm & PAGINATION_LIMIT:
        return ("paginate", {"params": [p.name for p in params]})

    # Single-date
    has_date = any(norm(p.name) in DATE_PARAM_CANDIDATES for p in params)
    if has_date:
        other_required = [p for p in req if norm(p.name) not in DATE_PARAM_CANDIDATES]
        if not req or (len(req) == 1 and norm(req[0].name) in DATE_PARAM_CANDIDATES):
            for p in params:
                if norm(p.name) in DATE_PARAM_CANDIDATES:
                    return ("single_date", {"param": p.name})
        else:
            return ("skip", "extra required params with single date")

    # Date-range (no 'limit' to avoid confusion)
    has_start = any(norm(p.name) in START_DATE_CANDS for p in params)
    has_end   = any(norm(p.name) in END_DATE_CANDS   for p in params)
    has_limit = any(norm(p.name) in PAGINATION_LIMIT for p in params)
    if has_start and has_end and not has_limit:
        unknown_required = [
            p for p in req
            if norm(p.name) not in (START_DATE_CANDS | END_DATE_CANDS)
        ]
        if not unknown_required:
            return ("date_range", {"params": [p.name for p in params]})

    return ("skip", "unsupported signature")

# --------------- Discovery helpers ---------------

def discover_activity_ids(client: Garmin, strategies: dict, start_d: date, end_d: date, page_size: int, rate_sleep: float, log_path: str):
    aids = set()
    # A) scan one page of any paginate getter
    for n, (strategy, _) in strategies.items():
        if strategy != "paginate":
            continue
        func = getattr(client, n)
        try:
            sig = inspect.signature(func)
            start_kw = limit_kw = None
            for p in sig.parameters.values():
                if norm(p.name) in PAGINATION_START and start_kw is None: start_kw = p.name
                if norm(p.name) in PAGINATION_LIMIT and limit_kw is None: limit_kw = p.name
            if not start_kw or not limit_kw:
                continue
            sample = func(**{start_kw: 0, limit_kw: min(50, page_size)})
            if isinstance(sample, list):
                for row in sample:
                    if isinstance(row, dict) and "activityId" in row:
                        aids.update(r.get("activityId") for r in sample if isinstance(r, dict) and "activityId" in r)
                        append_event(log_path, {"event": "discover_activity_ids", "source": n, "found": len(aids)})
                        break
        except Exception:
            pass
        if aids:
            break
        time.sleep(rate_sleep)

    # B) last activity
    try:
        if hasattr(client, "get_last_activity"):
            last_act = client.get_last_activity()
            if isinstance(last_act, dict) and "activityId" in last_act:
                aids.add(last_act["activityId"])
                append_event(log_path, {"event": "discover_activity_ids", "source": "get_last_activity", "found": len(aids)})
    except Exception:
        pass
    time.sleep(rate_sleep)

    # C) activities by date
    try:
        if hasattr(client, "get_activities_by_date"):
            lst = client.get_activities_by_date(startdate=iso(start_d), enddate=iso(end_d))
            if isinstance(lst, list):
                before = len(aids)
                aids.update(a.get("activityId") for a in lst if isinstance(a, dict) and "activityId" in a)
                if len(aids) != before:
                    append_event(log_path, {"event": "discover_activity_ids", "source": "get_activities_by_date", "found": len(aids)})
    except Exception:
        pass

    return sorted([a for a in aids if isinstance(a, int)])

def discover_device_ids(client: Garmin, log_path: str):
    ids = []
    try:
        if hasattr(client, "get_devices"):
            devs = client.get_devices()
            if isinstance(devs, list):
                for d in devs:
                    for k in ("deviceId", "device_id", "id"):
                        if isinstance(d, dict) and k in d:
                            ids.append(d[k]); break
            append_event(log_path, {"event": "discover_device_ids", "count": len(ids)})
    except Exception:
        pass
    # unique preserve order
    seen, uniq = set(), []
    for i in ids:
        if i not in seen:
            seen.add(i); uniq.append(i)
    return uniq

# --------------- Progress UI helpers ---------------

def make_bar(total: Optional[int], desc: str):
    if tqdm:
        return tqdm(total=total, desc=desc, unit="it", leave=False, dynamic_ncols=True)
    # fallback: simple object with update/close
    class _Bar:
        def __init__(self, total, desc):
            self.total = total
            self.n = 0
            self.desc = desc
            print(f"[..] {desc} ({'?' if total is None else total} total)")
        def update(self, k=1):
            self.n += k
            if self.total:
                pct = int(self.n / self.total * 100) if self.total else 0
                print(f"\r[##] {self.desc}: {self.n}/{self.total} ({pct}%)", end="", flush=True)
            else:
                print(f"\r[##] {self.desc}: {self.n}", end="", flush=True)
        def close(self):
            print()
    return _Bar(total, desc)

# --------------- Core executor ---------------

def call_method(client: Garmin, mname: str, func, strategy: str, details: dict,
                start_d: date, end_d: date, max_pages: int, page_size: int,
                activity_ids: Optional[list[int]], device_ids: Optional[list[Any]],
                rate_sleep: float, log_path: str):
    results = []
    try:
        if strategy == "noargs":
            append_event(log_path, {"event": "start", "method": mname, "strategy": strategy})
            out = func()
            append_event(log_path, {"event": "done", "method": mname, "items": (len(out) if isinstance(out, list) else 1)})
            return out

        if strategy == "single_date":
            param = details["param"]
            total_days = (end_d - start_d).days + 1
            bar = make_bar(total_days, f"{mname} (per-day)")
            per_day = []
            for d in daterange(start_d, end_d):
                try:
                    data = func(**{param: iso(d)})
                    per_day.append({"date": iso(d), "data": data})
                    append_event(log_path, {"event": "tick", "method": mname, "date": iso(d)})
                except Exception as e:
                    per_day.append({"date": iso(d), "error": str(e)})
                    append_event(log_path, {"event": "error", "method": mname, "date": iso(d), "error": str(e)})
                bar.update(1)
                time.sleep(rate_sleep)
            bar.close()
            return per_day

        if strategy == "date_range":
            kwargs = {}
            for p in details["params"]:
                pn = norm(p)
                if pn in PAGINATION_LIMIT:
                    continue
                if pn in START_DATE_CANDS:
                    kwargs[p] = iso(start_d)
                elif pn in END_DATE_CANDS:
                    kwargs[p] = iso(end_d)
            append_event(log_path, {"event": "start", "method": mname, "strategy": strategy, "kwargs": kwargs})
            out = func(**kwargs)
            append_event(log_path, {"event": "done", "method": mname, "items": (len(out) if isinstance(out, list) else 1)})
            return out

        if strategy == "paginate":
            # find start/limit
            sig = inspect.signature(func)
            start_kw = limit_kw = None
            for p in sig.parameters.values():
                if norm(p.name) in PAGINATION_START and start_kw is None: start_kw = p.name
                if norm(p.name) in PAGINATION_LIMIT and limit_kw is None: limit_kw = p.name
            if not start_kw or not limit_kw:
                return {"error": "could_not_detect_pagination_params"}

            bar = make_bar(max_pages, f"{mname} (pages)")
            agg, page = [], 0
            while True:
                kwargs = {start_kw: page * page_size, limit_kw: page_size}
                try:
                    chunk = func(**kwargs)
                except GarminConnectTooManyRequestsError:
                    append_event(log_path, {"event": "rate_limit", "method": mname, "page": page})
                    time.sleep(max(2.5, rate_sleep)); continue
                except Exception as e:
                    agg.append({"page": page, "error": str(e)})
                    append_event(log_path, {"event": "error", "method": mname, "page": page, "error": str(e)})
                    break
                if not chunk or (isinstance(chunk, list) and len(chunk) == 0):
                    append_event(log_path, {"event": "empty", "method": mname, "page": page})
                    break
                agg.extend(chunk if isinstance(chunk, list) else [chunk])
                page += 1
                bar.update(1)
                append_event(log_path, {"event": "page", "method": mname, "page": page, "items": (len(chunk) if isinstance(chunk, list) else 1)})
                if page >= max_pages:
                    break
                time.sleep(rate_sleep)
            bar.close()
            return agg

        if strategy == "by_activity_id":
            if not activity_ids:
                return {"error": "no_activities_found_for_id_calls"}
            bar = make_bar(len(activity_ids), f"{mname} (activity IDs)")
            param = details["param"]
            per_act = []
            for aid in activity_ids:
                try:
                    data = func(**{param: aid})
                    per_act.append({"activityId": aid, "data": data})
                    append_event(log_path, {"event": "tick", "method": mname, "activityId": aid})
                except Exception as e:
                    per_act.append({"activityId": aid, "error": str(e)})
                    append_event(log_path, {"event": "error", "method": mname, "activityId": aid, "error": str(e)})
                bar.update(1)
                time.sleep(rate_sleep)
            bar.close()
            return per_act

        if strategy == "by_device_id":
            if not device_ids:
                return {"error": "no_devices_found_for_id_calls"}
            bar = make_bar(len(device_ids), f"{mname} (device IDs)")
            param = details["param"]
            per_dev = []
            for did in device_ids:
                try:
                    data = func(**{param: did})
                    per_dev.append({"deviceId": did, "data": data})
                    append_event(log_path, {"event": "tick", "method": mname, "deviceId": did})
                except Exception as e:
                    per_dev.append({"deviceId": did, "error": str(e)})
                    append_event(log_path, {"event": "error", "method": mname, "deviceId": did, "error": str(e)})
                bar.update(1)
                time.sleep(rate_sleep)
            bar.close()
            return per_dev

        return {"error": f"unknown_strategy:{strategy}"}

    except Exception as e:
        append_event(log_path, {"event": "fatal_error", "method": mname, "error": str(e)})
        return {"error": str(e)}

# --------------- Main ---------------

def main():
    ap = argparse.ArgumentParser(description="Dump all Garmin Connect data with progress UI (no hardcoding).")
    ap.add_argument("--email", default=os.getenv("GARMIN_EMAIL"), help="Garmin email (or env GARMIN_EMAIL)")
    ap.add_argument("--password", default=os.getenv("GARMIN_PASSWORD"), help="Garmin password (or env GARMIN_PASSWORD)")
    ap.add_argument("--totp-secret", default=os.getenv("GARMIN_TOTP_SECRET"), help="Optional TOTP base32 secret")
    ap.add_argument("--out", default="./garmin_out", help="Output directory")
    ap.add_argument("--from", dest="date_from", help="Start date YYYY-MM-DD (else prompted)")
    ap.add_argument("--to", dest="date_to", help="End date YYYY-MM-DD (else prompted)")
    ap.add_argument("--days", type=int, default=14, help="Default range if prompting (last N days)")
    ap.add_argument("--page-size", type=int, default=100, help="Pagination page size")
    ap.add_argument("--max-pages", type=int, default=10, help="Max pages per pageable getter")
    ap.add_argument("--rate-sleep", type=float, default=0.15, help="Seconds to sleep between calls (default 0.15)")
    ap.add_argument("--list-only", action="store_true", help="List detectable methods/strategies and exit")
    ap.add_argument("--only", help="Regex to include only methods matching (e.g. '^get_(steps|sleep)_data$')")
    ap.add_argument("--skip", help="Regex to skip methods matching (e.g. 'badge|gear')")
    args = ap.parse_args()

    email = args.email or input("Garmin email: ").strip()
    password = args.password or getpass.getpass("Garmin password: ")

    # Date range
    if args.date_from or args.date_to:
        if not (args.date_from and args.date_to):
            print("Both --from and --to are required if specifying dates.", file=sys.stderr)
            sys.exit(2)
        start_d, end_d = parse_date(args.date_from), parse_date(args.date_to)
        if start_d > end_d:
            start_d, end_d = end_d, start_d
    else:
        start_d, end_d = prompt_date_range_interactive(default_days=args.days)

    ensure_dir(args.out)
    progress_log = os.path.join(args.out, "progress.jsonl")

    # Graceful Ctrl-C: keep partial index
    interrupted = {"flag": False}
    def _sigint(signum, frame):
        interrupted["flag"] = True
        print("\n^C received — finishing current step and writing partial results…")
    signal.signal(signal.SIGINT, _sigint)

    # Login
    try:
        client = login(email, password, args.totp_secret)
    except Exception as e:
        print(f"Login failed: {e}", file=sys.stderr)
        sys.exit(2)

    # Introspect getters
    method_names = sorted([n for n in dir(client) if n.startswith("get_") and callable(getattr(client, n))])

    # Detect strategies
    strategies: dict[str, tuple[str, Any]] = {}
    for n in method_names:
        func = getattr(client, n)
        try:
            sig = inspect.signature(func)
            strategies[n] = detect_strategy(sig)
        except Exception:
            strategies[n] = ("skip", "no_signature")

    # Filters
    if args.only:
        rx_only = re.compile(args.only)
        method_names = [m for m in method_names if rx_only.search(m)]
    if args.skip:
        rx_skip = re.compile(args.skip)
        method_names = [m for m in method_names if not rx_skip.search(m)]

    if args.list_only:
        print("Detected getters (name — strategy):")
        for n in method_names:
            print(f" - {n} -> {strategies.get(n)}")
        return

    index = {
        "run_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "range": {"start": iso(start_d), "end": iso(end_d)},
        "page_size": args.page_size,
        "max_pages": args.max_pages,
        "rate_sleep": args.rate_sleep,
        "methods": [],
    }

    # Discover IDs if needed
    need_activity_ids = any(s[0] == "by_activity_id" for s in strategies.values() if s)
    need_device_ids   = any(s[0] == "by_device_id" for s in strategies.values() if s)

    activity_ids: Optional[list[int]] = []
    device_ids: Optional[list[Any]] = []

    if need_activity_ids:
        print("Discovering activity IDs…")
        activity_ids = discover_activity_ids(client, strategies, start_d, end_d, args.page_size, args.rate_sleep, progress_log)
        print(f"  found {len(activity_ids)} activity IDs")
    if need_device_ids:
        print("Discovering device IDs…")
        device_ids = discover_device_ids(client, progress_log)
        print(f"  found {len(device_ids)} devices")

    # Execute methods
    total_methods = len(method_names)
    master_bar = make_bar(total_methods, "All methods")
    for n in method_names:
        strategy, detail = strategies.get(n, ("skip", "unknown"))
        record = {"method": n, "strategy": strategy, "detail": detail}
        func = getattr(client, n)

        if interrupted["flag"]:
            record["status"] = "skipped"
            record["reason"] = "interrupted"
            index["methods"].append(record)
            break

        if strategy == "skip":
            record["status"] = "skipped"
            record["reason"] = detail
            index["methods"].append(record)
            master_bar.update(1)
            continue

        out_path = os.path.join(args.out, f"{n}.json")
        print(f"\n▶ {n} [{strategy}]")

        data = call_method(
            client, n, func, strategy, detail or {},
            start_d, end_d, args.max_pages, args.page_size,
            activity_ids, device_ids,
            args.rate_sleep, progress_log
        )
        try:
            write_json(out_path, data)
            if isinstance(data, dict) and "error" in data:
                record["status"] = "error"
                record["error"] = data["error"]
            else:
                record["status"] = "ok"
                record["items"] = (len(data) if isinstance(data, list) else 1)
        except Exception as e:
            record["status"] = "error"
            record["error"] = f"write_failed:{e}"

        index["methods"].append(record)
        master_bar.update(1)

    master_bar.close()
    write_json(os.path.join(args.out, "dump_index.json"), index)
    print(f"\nDone. Wrote {len(index['methods'])} files under {os.path.abspath(args.out)}")
    errs = [m for m in index["methods"] if m.get("status") == "error"]
    skips = [m for m in index["methods"] if m.get("status") == "skipped"]
    if errs:
        print(f"Errors: {len(errs)}  (see dump_index.json)")
    if skips:
        print(f"Skipped: {len(skips)}  (see dump_index.json)")
    print(f"Progress log: {progress_log}")

if __name__ == "__main__":
    main()