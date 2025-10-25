#!/usr/bin/env python3
# cdr_report.py
# Usage:
#   python3 cdr_report.py --input cdr.csv --number 03123456789 --months 2
# Or specify dates:
#   python3 cdr_report.py --input cdr.csv --number 03123456789 --from 2025-01-01 --to 2025-06-30

import csv
import argparse
from datetime import datetime, timedelta
import sys
from pathlib import Path

DATE_FORMATS = [
    "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d", "%d-%m-%Y %H:%M:%S", "%d/%m/%Y %H:%M:%S",
    "%d-%m-%Y", "%d/%m/%Y"
]

def parse_date(s):
    if s is None or s == "":
        return None
    s = s.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt)
        except Exception:
            pass
    # try a loose parse for common variants
    try:
        return datetime.fromisoformat(s)
    except Exception:
        raise ValueError(f"Unrecognized date format: {s}")

def normalize_number(n):
    return "".join(ch for ch in str(n) if ch.isdigit())

def main():
    p = argparse.ArgumentParser(description="Simple CDR extractor & totals")
    p.add_argument("--input", "-i", required=True, help="CDR CSV file (columns: caller,callee,start_time,duration_seconds,call_type)")
    p.add_argument("--number", "-n", required=True, help="Phone number to search (any format)")
    p.add_argument("--months", "-m", type=int, choices=[1,2,3,6,12], help="Lookback months (optional)")
    p.add_argument("--from", dest="from_date", help="Start date (YYYY-MM-DD)")
    p.add_argument("--to", dest="to_date", help="End date (YYYY-MM-DD)")
    p.add_argument("--out", "-o", default="matched_cdrs.csv", help="Output CSV for matched records")
    args = p.parse_args()

    infile = Path(args.input)
    if not infile.exists():
        print("Input file not found:", infile, file=sys.stderr); sys.exit(1)

    target = normalize_number(args.number)
    # determine date range
    now = datetime.now()
    if args.from_date or args.to_date:
        start = parse_date(args.from_date) if args.from_date else datetime(1970,1,1)
        end = parse_date(args.to_date) if args.to_date else now
    elif args.months:
        end = now
        start = now - timedelta(days=30*args.months)
    else:
        # default last 2 months
        end = now
        start = now - timedelta(days=60)

    matched = []
    total_duration = 0
    total_calls = 0

    with infile.open(newline='', encoding='utf-8') as fh:
        reader = csv.DictReader(fh)
        # attempt to find likely date and number columns
        cols = [c.lower() for c in reader.fieldnames]
        # expected names
        caller_col = next((c for c in reader.fieldnames if c.lower() in ("caller","calling","src","msisdn","from")), None)
        callee_col = next((c for c in reader.fieldnames if c.lower() in ("callee","called","dst","to")), None)
        time_col = next((c for c in reader.fieldnames if c.lower() in ("start_time","start","timestamp","call_start","date")), None)
        dur_col = next((c for c in reader.fieldnames if c.lower() in ("duration_seconds","duration","call_duration","secs")), None)

        if not time_col or not (caller_col or callee_col):
            print("CSV missing expected columns. Required at least time + caller/callee.", file=sys.stderr)
            print("Found columns:", reader.fieldnames, file=sys.stderr)
            sys.exit(1)

        for row in reader:
            try:
                t = parse_date(row.get(time_col, ""))
            except Exception:
                # skip rows with bad date
                continue
            if t is None or not (start <= t <= end):
                continue

            caller = normalize_number(row.get(caller_col,"")) if caller_col else ""
            callee = normalize_number(row.get(callee_col,"")) if callee_col else ""
            if target not in (caller, callee):
                continue

            # parse duration
            dur_raw = row.get(dur_col, "") if dur_col else ""
            try:
                dur = int(float(dur_raw)) if dur_raw != "" else 0
            except Exception:
                # try HH:MM:SS
                if ":" in dur_raw:
                    parts = dur_raw.split(":")
                    secs = 0
                    for x in parts:
                        secs = secs*60 + int(x)
                    dur = secs
                else:
                    dur = 0

            total_calls += 1
            total_duration += dur
            matched.append(row)

    # write matched CSV
    if matched:
        with open(args.out, "w", newline='', encoding='utf-8') as ofh:
            writer = csv.DictWriter(ofh, fieldnames=matched[0].keys())
            writer.writeheader()
            writer.writerows(matched)

    # print summary
    print("Search number:", args.number)
    print("Date range:", start.strftime("%Y-%m-%d"), "to", end.strftime("%Y-%m-%d"))
    print("Matched calls:", total_calls)
    # human-friendly duration
    hrs = total_duration // 3600
    mins = (total_duration % 3600) // 60
    secs = total_duration % 60
    print(f"Total duration: {total_duration} seconds ({hrs}h {mins}m {secs}s)")
    print("Matched rows saved to:", args.out)

if __name__ == "__main__":
    main()
