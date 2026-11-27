#!/usr/bin/env python3
"""Online Bookstore — An e-commerce bookstore with product listings, a shopping cart and orders.

Architecture
------------
This module is the **service layer**: pure functions that own the data
and the rules. They raise :class:`BookstoreError` on bad input or a missing
record instead of printing or exiting, so the command-line app and the
Flask web app (``app.py``) can both use them.

Records are stored in ``books.json`` next to this file. Standard library
only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "books.json")

# Field specs drive validation, the CLI and the web forms.
# kind: str | text | int | float | date | choice | bool | email | url
FIELDS = [{'name': 'title', 'label': 'Title', 'kind': 'str', 'required': True}, {'name': 'author', 'label': 'Author', 'kind': 'str', 'required': True}, {'name': 'category', 'label': 'Category', 'kind': 'choice', 'required': True, 'choices': ['Fiction', 'Non-Fiction', 'Science', 'History', 'Children', 'Technology']}, {'name': 'price', 'label': 'Price', 'kind': 'float', 'required': True, 'min': 0}, {'name': 'stock', 'label': 'Stock', 'kind': 'int', 'required': False, 'min': 0, 'default': 0}, {'name': 'isbn', 'label': 'ISBN', 'kind': 'str', 'required': False}]
STATUS_FIELD = None
STATUSES = []


class BookstoreError(ValueError):
    """Raised when an operation is invalid (bad input, missing record)."""


def load_all() -> list[dict]:
    """Load all records from :data:`DATA_FILE` (empty list if missing)."""
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            print(f"Warning: {DATA_FILE} is corrupted; starting with an "
                  "empty list.", file=sys.stderr)
            return []
    return data if isinstance(data, list) else []


def save_all(records: list[dict]) -> None:
    """Persist ``records`` to :data:`DATA_FILE` as indented JSON."""
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def next_id(records: list[dict]) -> int:
    """Return the next free id for ``records``."""
    return max((r["id"] for r in records), default=0) + 1


def find(records: list[dict], record_id: int) -> dict | None:
    """Return the record with ``record_id``, or ``None``."""
    for record in records:
        if record["id"] == record_id:
            return record
    return None


def field_spec(name: str) -> dict | None:
    """Return the field spec for ``name``, or ``None``."""
    for spec in FIELDS:
        if spec["name"] == name:
            return spec
    return None


def clean_value(spec: dict, raw, partial: bool = False):
    """Validate and normalise one raw value against ``spec``.

    Returns the cleaned value, or ``None`` when the value is empty and
    the field is not required. Raises :class:`BookstoreError` on bad input.
    """
    name, kind = spec["name"], spec["kind"]
    label = spec.get("label", name)
    if raw is None or (isinstance(raw, str) and raw.strip() == ""):
        if "default" in spec:
            return spec["default"]
        if spec.get("required") and not partial:
            raise BookstoreError(f"{label} is required.")
        return spec.get("default")
    if kind in ("str", "text"):
        value = str(raw).strip()
        if spec.get("required") and not value:
            raise BookstoreError(f"{label} is required.")
        return value
    if kind == "int":
        try:
            value = int(raw)
        except (TypeError, ValueError):
            raise BookstoreError(f"{label} must be a whole number, got {raw!r}.")
        if spec.get("min") is not None and value < spec["min"]:
            raise BookstoreError(f"{label} must be at least {spec['min']}.")
        return value
    if kind == "float":
        try:
            value = float(raw)
        except (TypeError, ValueError):
            raise BookstoreError(f"{label} must be a number, got {raw!r}.")
        if spec.get("min") is not None and value < spec["min"]:
            raise BookstoreError(f"{label} must be at least {spec['min']}.")
        return round(value, 2)
    if kind == "date":
        try:
            return datetime.strptime(str(raw).strip(), "%Y-%m-%d").date().isoformat()
        except ValueError:
            raise BookstoreError(f"{label} must be a date as YYYY-MM-DD, got {raw!r}.")
    if kind == "choice":
        value = str(raw).strip()
        if value not in spec["choices"]:
            raise BookstoreError(f"{label} must be one of "
                          f"{', '.join(spec['choices'])}, got {value!r}.")
        return value
    if kind == "bool":
        if isinstance(raw, bool):
            return raw
        return str(raw).lower() in ("1", "true", "yes", "on")
    if kind == "email":
        value = str(raw).strip()
        if "@" not in value or "." not in value.split("@")[-1]:
            raise BookstoreError(f"{label} must be a valid email address, got {value!r}.")
        return value
    if kind == "url":
        value = str(raw).strip()
        if not value.startswith(("http://", "https://")):
            raise BookstoreError(f"{label} must start with http:// or https://, "
                          f"got {value!r}.")
        return value
    return raw


def validate(data: dict, partial: bool = False) -> dict:
    """Validate ``data`` against :data:`FIELDS` and return cleaned values.

    Unknown keys are ignored. With ``partial=True`` only the keys
    present are validated (for edits).
    """
    cleaned = {}
    for spec in FIELDS:
        if spec["name"] in data:
            cleaned[spec["name"]] = clean_value(spec, data[spec["name"]],
                                                partial=partial)
        elif not partial:
            cleaned[spec["name"]] = clean_value(spec, None)
    return cleaned


def _record_defaults(record: dict, records: list[dict]) -> dict:
    """Extra defaults applied to a new record (overridden by extras)."""
    return {}


def add_record(data: dict) -> dict:
    """Validate ``data``, create a record, persist it and return it."""
    cleaned = validate(data)
    records = load_all()
    record = {"id": next_id(records), **cleaned,
              "created": date.today().isoformat()}
    record.update(_record_defaults(record, records))
    records.append(record)
    save_all(records)
    return record


def list_records(search: str = "", status: str = "", **filters) -> list[dict]:
    """Return records filtered by search text, status and field filters.

    ``search`` matches any string field case-insensitively; ``status``
    filters on :data:`STATUS_FIELD`; extra ``filters`` match exact
    field values (empty values are ignored).
    """
    records = load_all()
    if STATUS_FIELD and status:
        if status not in STATUSES:
            raise BookstoreError(f"Invalid status {status!r}: expected one of "
                          f"{', '.join(STATUSES)}.")
        records = [r for r in records if r.get(STATUS_FIELD) == status]
    for key, value in filters.items():
        if value in (None, ""):
            continue
        if key.startswith("min_"):
            field = key[4:]
            records = [r for r in records
                       if (r.get(field) is not None
                           and float(r.get(field)) >= float(value))]
        elif key.startswith("max_"):
            field = key[4:]
            records = [r for r in records
                       if (r.get(field) is not None
                           and float(r.get(field)) <= float(value))]
        else:
            records = [r for r in records if str(r.get(key, "")) == str(value)]
    if search:
        needle = search.strip().lower()
        def matches(record):
            for spec in FIELDS:
                if spec["kind"] in ("str", "text", "choice", "email", "url"):
                    if needle in str(record.get(spec["name"], "")).lower():
                        return True
            return False
        records = [r for r in records if matches(r)]
    return records


def update_record(record_id: int, data: dict) -> dict:
    """Update a record with the validated fields in ``data``."""
    records = load_all()
    record = find(records, record_id)
    if record is None:
        raise BookstoreError(f"No record with id {record_id}.")
    cleaned = validate(data, partial=True)
    changed = [k for k, v in cleaned.items() if v is not None]
    if not changed:
        raise BookstoreError("Nothing to change — pass at least one field to update.")
    for key in changed:
        record[key] = cleaned[key]
    save_all(records)
    return record


def delete_record(record_id: int) -> dict:
    """Delete a record and return it."""
    records = load_all()
    record = find(records, record_id)
    if record is None:
        raise BookstoreError(f"No record with id {record_id}.")
    records.remove(record)
    save_all(records)
    return record


def get_record(record_id: int) -> dict:
    """Return one record or raise :class:`BookstoreError` when missing."""
    record = find(load_all(), record_id)
    if record is None:
        raise BookstoreError(f"No record with id {record_id}.")
    return record


def stats() -> dict:
    """Return ``{"total", ...}`` counts, including one per status."""
    records = load_all()
    result: dict = {"total": len(records)}
    if STATUS_FIELD:
        for status in STATUSES:
            result[status] = sum(1 for r in records
                                 if r.get(STATUS_FIELD) == status)
    return result


def format_record(record: dict) -> str:
    """Render one record as a multi-line string for the command line."""
    lines = [f"[{record['id']}]"]
    for spec in FIELDS:
        value = record.get(spec["name"], "-")
        if isinstance(value, list):
            value = f"{len(value)} item(s)"
        lines.append(f"    {spec.get('label', spec['name'])}: {value}")
    return "\n".join(lines)



import secrets

CART_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cart.json")
ORDERS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "orders.json")
ORDER_STATUSES = ("placed", "shipped", "delivered", "cancelled")


def load_cart() -> list[dict]:
    """Load the shopping cart (list of ``{"book_id", "qty"}``)."""
    if not os.path.exists(CART_FILE):
        return []
    with open(CART_FILE, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            return []
    return data if isinstance(data, list) else []


def save_cart(cart: list[dict]) -> None:
    """Persist the shopping cart."""
    with open(CART_FILE, "w", encoding="utf-8") as f:
        json.dump(cart, f, indent=2, ensure_ascii=False)


def load_orders() -> list[dict]:
    """Load all orders (empty list when none exist yet)."""
    if not os.path.exists(ORDERS_FILE):
        return []
    with open(ORDERS_FILE, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            return []
    return data if isinstance(data, list) else []


def save_orders(orders: list[dict]) -> None:
    """Persist ``orders``."""
    with open(ORDERS_FILE, "w", encoding="utf-8") as f:
        json.dump(orders, f, indent=2, ensure_ascii=False)


def cart_details() -> tuple[list[dict], float]:
    """Return ``(lines, total)`` with book info joined onto cart lines."""
    books = {b["id"]: b for b in load_all()}
    lines, total = [], 0.0
    for line in load_cart():
        book = books.get(line["book_id"])
        if book is None:
            continue
        subtotal = round(book["price"] * line["qty"], 2)
        total += subtotal
        lines.append({**line, "title": book["title"],
                      "price": book["price"], "subtotal": subtotal})
    return lines, round(total, 2)


def add_to_cart(book_id: int, qty: int = 1) -> list[dict]:
    """Add ``qty`` of a book to the cart (checks stock).

    Raises :class:`BookstoreError` on a missing book, a bad quantity
    or insufficient stock.
    """
    if qty < 1:
        raise BookstoreError("Quantity must be at least 1.")
    book = get_record(book_id)
    cart = load_cart()
    current = sum(l["qty"] for l in cart if l["book_id"] == book_id)
    if current + qty > int(book.get("stock") or 0):
        raise BookstoreError(
            f"Only {book.get('stock') or 0} copy(ies) of "
            f"{book['title']!r} in stock.")
    for line in cart:
        if line["book_id"] == book_id:
            line["qty"] += qty
            break
    else:
        cart.append({"book_id": book_id, "qty": qty})
    save_cart(cart)
    return cart


def remove_from_cart(book_id: int) -> list[dict]:
    """Remove a book from the cart entirely."""
    cart = [l for l in load_cart() if l["book_id"] != book_id]
    save_cart(cart)
    return cart


def checkout(customer: str, email: str) -> dict:
    """Turn the cart into an order, decrement stock and empty the cart.

    Raises :class:`BookstoreError` on a blank name/email, an empty
    cart or insufficient stock.
    """
    customer = (customer or "").strip()
    email = (email or "").strip()
    if not customer:
        raise BookstoreError("Customer name is required.")
    if "@" not in email:
        raise BookstoreError("A valid email address is required.")
    lines, total = cart_details()
    if not lines:
        raise BookstoreError("The cart is empty — add a book first.")
    books = load_all()
    for line in lines:
        book = find(books, line["book_id"])
        if int(book.get("stock") or 0) < line["qty"]:
            raise BookstoreError(
                f"Only {book.get('stock') or 0} copy(ies) of "
                f"{book['title']!r} left in stock.")
    for line in lines:
        book = find(books, line["book_id"])
        book["stock"] = int(book.get("stock") or 0) - line["qty"]
    save_all(books)
    orders = load_orders()
    order = {
        "id": next_id(orders), "customer": customer, "email": email,
        "items": [{"book_id": l["book_id"], "title": l["title"],
                   "qty": l["qty"], "price": l["price"],
                   "subtotal": l["subtotal"]} for l in lines],
        "total": total, "status": "placed",
        "code": "ORD-" + secrets.token_hex(3).upper(),
        "created": date.today().isoformat(),
    }
    orders.append(order)
    save_orders(orders)
    save_cart([])
    return order


def set_order_status(order_id: int, status: str) -> dict:
    """Change an order's status and return it."""
    if status not in ORDER_STATUSES:
        raise BookstoreError(f"Invalid order status {status!r}: expected "
                             f"one of {', '.join(ORDER_STATUSES)}.")
    orders = load_orders()
    order = find(orders, order_id)
    if order is None:
        raise BookstoreError(f"No order with id {order_id}.")
    order["status"] = status
    save_orders(orders)
    return order


def index_extra() -> dict:
    """Extra context for the dashboard: cart lines and order count."""
    lines, total = cart_details()
    return {"cart_lines": lines, "cart_total": total,
            "order_count": len(load_orders())}



# ---------------------------------------------------------------------------
# Command-line wrappers
# ---------------------------------------------------------------------------

def cmd_add(args: argparse.Namespace) -> int:
    """Add a record from parsed CLI arguments."""
    try:
        data = {spec["name"]: getattr(args, spec["name"], None)
                for spec in FIELDS}
        record = add_record(data)
    except BookstoreError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Added [{record['id']}].")
    print(format_record(record))
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    """List records from parsed CLI arguments."""
    try:
        kwargs = {}
        if STATUS_FIELD:
            kwargs["status"] = args.status or ""
        for spec in FIELDS:
            if spec["kind"] == "choice" and spec["name"] != STATUS_FIELD:
                value = getattr(args, spec["name"], None)
                if value:
                    kwargs[spec["name"]] = value
        records = list_records(search=args.search or "", **kwargs)
    except BookstoreError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if not records:
        print("No records found.")
        return 0
    for record in records:
        print(format_record(record))
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    """Show one record from parsed CLI arguments."""
    try:
        record = get_record(args.id)
    except BookstoreError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(format_record(record))
    return 0


def cmd_edit(args: argparse.Namespace) -> int:
    """Edit a record from parsed CLI arguments."""
    data = {spec["name"]: getattr(args, spec["name"], None)
            for spec in FIELDS
            if getattr(args, spec["name"], None) is not None}
    try:
        record = update_record(args.id, data)
    except BookstoreError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Updated [{record['id']}].")
    print(format_record(record))
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    """Delete a record from parsed CLI arguments."""
    try:
        record = delete_record(args.id)
    except BookstoreError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Deleted [{record['id']}].")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    """Print record statistics."""
    result = stats()
    for key, value in result.items():
        print(f"{key}: {value}")
    return 0



def cmd_cart_add(args: argparse.Namespace) -> int:
    """Add a book to the cart from parsed CLI arguments."""
    try:
        add_to_cart(args.id, args.qty)
    except BookstoreError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Added {args.qty} copy(ies) of book [{args.id}] to the cart.")
    return 0


def cmd_cart(args: argparse.Namespace) -> int:
    """Show the cart from parsed CLI arguments."""
    lines, total = cart_details()
    if not lines:
        print("The cart is empty.")
        return 0
    for line in lines:
        print(f"  {line['title']} x{line['qty']} @ {line['price']} = "
              f"{line['subtotal']}")
    print(f"Total: {total}")
    return 0


def cmd_checkout(args: argparse.Namespace) -> int:
    """Check out the cart from parsed CLI arguments."""
    try:
        order = checkout(args.customer, args.email)
    except BookstoreError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Order {order['code']} placed — total {order['total']}.")
    return 0


def cmd_orders(args: argparse.Namespace) -> int:
    """List orders from parsed CLI arguments."""
    orders = load_orders()
    if not orders:
        print("No orders yet.")
        return 0
    for order in orders:
        items = ", ".join(f"{i['title']} x{i['qty']}"
                          for i in order["items"])
        print(f"[{order['id']}] {order['code']} — {order['customer']} "
              f"({order['status']}) total {order['total']}: {items}")
    return 0



def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="bookstore.py", description="Online Bookstore — An e-commerce bookstore with product listings, a shopping cart and orders.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Add a new record.")
    for spec in FIELDS:
        kwargs: dict = {"help": spec.get("label", spec["name"])}
        if spec["kind"] == "choice":
            kwargs["choices"] = spec["choices"]
        if not spec.get("required"):
            kwargs["default"] = None
        if spec["kind"] == "bool":
            kwargs["action"] = "store_true"
            kwargs.pop("default", None)
            kwargs["default"] = None
        p_add.add_argument(f"--{spec['name'].replace('_', '-')}", **kwargs)
    p_add.set_defaults(func=cmd_add)

    p_list = sub.add_parser("list", help="List records.")
    p_list.add_argument("--search", default="", help="Search text.")
    if STATUS_FIELD:
        p_list.add_argument("--status", choices=STATUSES, default=None,
                            help="Filter by status.")
    for spec in FIELDS:
        if spec["kind"] == "choice" and spec["name"] != STATUS_FIELD:
            p_list.add_argument(f"--{spec['name'].replace('_', '-')}",
                                choices=spec["choices"], default=None,
                                help=f"Filter by {spec.get('label', spec['name'])}.")
    p_list.set_defaults(func=cmd_list)

    p_show = sub.add_parser("show", help="Show one record.")
    p_show.add_argument("id", type=int, help="Record id.")
    p_show.set_defaults(func=cmd_show)

    p_edit = sub.add_parser("edit", help="Edit a record.")
    p_edit.add_argument("id", type=int, help="Record id.")
    for spec in FIELDS:
        kwargs = {"help": f"New {spec.get('label', spec['name'])}.",
                  "default": None}
        if spec["kind"] == "choice":
            kwargs["choices"] = spec["choices"]
        if spec["kind"] == "bool":
            kwargs["action"] = "store_true"
        p_edit.add_argument(f"--{spec['name'].replace('_', '-')}", **kwargs)
    p_edit.set_defaults(func=cmd_edit)

    p_delete = sub.add_parser("delete", help="Delete a record.")
    p_delete.add_argument("id", type=int, help="Record id.")
    p_delete.set_defaults(func=cmd_delete)

    p_stats = sub.add_parser("stats", help="Show statistics.")
    p_stats.set_defaults(func=cmd_stats)

    
    p_ca = sub.add_parser("cart-add", help="Add a book to the cart.")
    p_ca.add_argument("id", type=int, help="Book id.")
    p_ca.add_argument("--qty", type=int, default=1, help="Quantity.")
    p_ca.set_defaults(func=cmd_cart_add)

    p_cart = sub.add_parser("cart", help="Show the shopping cart.")
    p_cart.set_defaults(func=cmd_cart)

    p_co = sub.add_parser("checkout", help="Check out the cart.")
    p_co.add_argument("--customer", required=True, help="Customer name.")
    p_co.add_argument("--email", required=True, help="Customer email.")
    p_co.set_defaults(func=cmd_checkout)

    p_ord = sub.add_parser("orders", help="List orders.")
    p_ord.set_defaults(func=cmd_orders)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point for the command-line app."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
