"""Read-only order/workshop reconciliation demo (Python 3.10+, standard library)."""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener, ProxyHandler

MAX_BYTES = 1_000_000
MAX_ROWS = 10_000
STATUSES = {"queued", "in_progress", "quality_check", "complete"}


def read_bounded(path: Path) -> str:
    with path.open("rb") as f:
        content = f.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise ValueError("Input exceeds 1 MB")
    return content.decode("utf-8-sig")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Redirects are not allowed in the demo")


def fetch_mock_api(url: str) -> str:
    """GET from a local-only mock endpoint; no credentials or remote network calls."""
    parts = urlsplit(url)
    if (parts.scheme != "http" or parts.hostname not in {"127.0.0.1", "localhost"}
            or parts.username or parts.password):
        raise ValueError("Only a local HTTP mock API is supported")
    opener = build_opener(ProxyHandler({}), NoRedirect())
    with opener.open(url, timeout=5) as response:
        payload = response.read(MAX_BYTES + 1)
    if len(payload) > MAX_BYTES:
        raise ValueError("Mock API response exceeds 1 MB")
    return payload.decode("utf-8")


def parse_sales(text: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text))
    required = {"order_id", "due_date", "quantity"}
    if (not reader.fieldnames or not required.issubset(reader.fieldnames)
            or len(reader.fieldnames) != len(set(reader.fieldnames))):
        raise ValueError("Sales CSV must contain order_id, due_date and quantity")
    records = []
    for index, row in enumerate(reader, start=2):
        if len(records) >= MAX_ROWS:
            raise ValueError("Too many sales rows")
        records.append({"row": index, **{key: row.get(key) for key in sorted(required)}})
    return records


def parse_workshop(text: str) -> list[dict]:
    rows = json.loads(text)
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError("Workshop data must be a JSON array of objects")
    if len(rows) > MAX_ROWS:
        raise ValueError("Too many workshop records")
    return rows


def normalise_id(value) -> str:
    if not isinstance(value, str):
        return ""
    result = value.strip().upper()
    return result if re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,39}", result) else ""


def positive_int(value) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ValueError("Invalid quantity")
    if isinstance(value, str) and not re.fullmatch(r"[0-9]+", value.strip()):
        raise ValueError("Invalid quantity")
    quantity = int(value)
    if not 1 <= quantity <= 100_000:
        raise ValueError("Quantity outside supported range")
    return quantity


def reconcile(sales: list[dict], workshop: list[dict], as_of: date) -> dict:
    """Return a deterministic exception report; never change source systems."""
    sales_ids = Counter(normalise_id(row.get("order_id")) for row in sales)
    workshop_ids = Counter(normalise_id(row.get("order_id")) for row in workshop)
    workshop_index = {
        normalise_id(row.get("order_id")): row
        for row in workshop
        if normalise_id(row.get("order_id")) and workshop_ids[normalise_id(row.get("order_id"))] == 1
    }
    exceptions = []
    clean = 0

    def flag(source, reference, issues, order_id=""):
        exceptions.append({"source": source, "reference": reference, "order_id": order_id,
                           "issues": issues})

    for row in sales:
        order_id = normalise_id(row.get("order_id"))
        row_number = row.get("row", "?")
        issues = []
        if not order_id:
            issues.append("invalid_order_id")
        elif sales_ids[order_id] > 1:
            issues.append("duplicate_sales_order")
        try:
            due = date.fromisoformat(row.get("due_date", "") or "")
        except (TypeError, ValueError):
            issues.append("invalid_due_date")
            due = None
        try:
            quantity = positive_int(row.get("quantity"))
        except (TypeError, ValueError):
            issues.append("invalid_sales_quantity")
            quantity = None
        # Never automatically match ambiguous or invalid records.
        if issues:
            flag("sales", row_number, issues, order_id)
            continue
        if workshop_ids[order_id] > 1:
            issues.append("duplicate_workshop_order")
        elif order_id not in workshop_index:
            issues.append("missing_workshop_order")
        else:
            work = workshop_index[order_id]
            status = work.get("status")
            if not isinstance(status, str) or status not in STATUSES:
                issues.append("invalid_workshop_status")
            else:
                if due < as_of and status != "complete":
                    issues.append("overdue_open_order")
            try:
                if positive_int(work.get("quantity")) != quantity:
                    issues.append("quantity_mismatch")
            except (TypeError, ValueError):
                issues.append("invalid_workshop_quantity")
        if issues:
            flag("sales", row_number, issues, order_id)
        else:
            clean += 1

    for index, work in enumerate(workshop, start=1):
        order_id = normalise_id(work.get("order_id"))
        if not order_id:
            flag("workshop", index, ["invalid_order_id"])
        elif order_id not in sales_ids:
            issues = ["orphan_workshop_order"]
            if workshop_ids[order_id] > 1:
                issues.append("duplicate_workshop_order")
            flag("workshop", index, issues, order_id)

    issue_counts = Counter(issue for item in exceptions for issue in item["issues"])
    return {"as_of": as_of.isoformat(), "sales_rows": len(sales),
            "workshop_records": len(workshop), "clean_sales_rows": clean,
            "sales_rows_for_review": len(sales) - clean,
            "exception_records": len(exceptions),
            "issue_counts": dict(sorted(issue_counts.items())),
            "exceptions": exceptions}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sales", type=Path, required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--workshop", type=Path)
    source.add_argument("--workshop-url")
    parser.add_argument("--as-of", type=date.fromisoformat, required=True)
    args = parser.parse_args(argv)
    try:
        sales = parse_sales(read_bounded(args.sales))
        data = read_bounded(args.workshop) if args.workshop else fetch_mock_api(args.workshop_url)
        result = reconcile(sales, parse_workshop(data), args.as_of)
    except (OSError, ValueError, csv.Error) as error:
        print(f"Input error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
