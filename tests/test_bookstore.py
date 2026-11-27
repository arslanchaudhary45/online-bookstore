"""Unit tests for bookstore core logic."""
import pytest

import bookstore as core


@pytest.fixture
def empty_store(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "DATA_FILE", str(tmp_path / "books.json"))
    return tmp_path


def _sample(**overrides):
    data = {'title': 'Test-Driven Development', 'author': 'Kent Beck', 'category': 'Technology', 'price': 3200, 'stock': 4, 'isbn': '9780321146533'}
    data.update(overrides)
    return data


def test_add_and_list(empty_store):
    record = core.add_record(_sample())
    assert record["id"] == 1
    records = core.list_records()
    assert len(records) == 1
    assert records[0]["id"] == record["id"]


def test_add_requires_required_fields(empty_store):
    with pytest.raises(core.BookstoreError):
        core.add_record(_sample(title=""))


def test_search_finds_matching_text(empty_store):
    core.add_record(_sample())
    needle = str(_sample()["title"])[:4]
    assert len(core.list_records(search=needle)) == 1
    assert core.list_records(search="zzzz-no-match") == []


def test_update_and_delete(empty_store):
    record = core.add_record(_sample())
    updated = core.update_record(record["id"], {"price": 3500})
    assert updated["id"] == record["id"]
    assert core.delete_record(record["id"])["id"] == record["id"]
    assert core.list_records() == []
    with pytest.raises(core.BookstoreError):
        core.get_record(record["id"])


def test_stats_counts(empty_store):
    core.add_record(_sample())
    core.add_record(_sample())
    assert core.stats()["total"] == 2


def test_update_missing_record_raises(empty_store):
    with pytest.raises(core.BookstoreError):
        core.update_record(999, {"price": 3500})



def test_cart_checkout_reduces_stock(empty_store, tmp_path, monkeypatch):
    monkeypatch.setattr(core, "CART_FILE", str(tmp_path / "cart.json"))
    monkeypatch.setattr(core, "ORDERS_FILE", str(tmp_path / "orders.json"))
    book = core.add_record(_sample())
    core.add_to_cart(book["id"], 2)
    lines, total = core.cart_details()
    assert total == 6400
    order = core.checkout("Arslan Nasir", "arslan@example.com")
    assert order["total"] == 6400
    assert core.get_record(book["id"])["stock"] == 2
    assert core.cart_details() == ([], 0.0)


def test_add_to_cart_over_stock_raises(empty_store, tmp_path, monkeypatch):
    monkeypatch.setattr(core, "CART_FILE", str(tmp_path / "cart.json"))
    book = core.add_record(_sample())
    with pytest.raises(core.BookstoreError):
        core.add_to_cart(book["id"], 99)

