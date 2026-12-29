from __future__ import annotations

from decimal import Decimal

import pytest

from app.adapters import crawl as crawl_adapter
from app.errors import DomainError
from app.services.common import make_dedupe_key, normalize_url


class _FakeResponse:
    def __init__(self, text: str, status_code: int = 200) -> None:
        self.text = text
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


TAOBAO_TRACKED = (
    "https://item.taobao.com/item.htm?ali_refid=abc&ali_trackid=def&id=903048350071"
    "&skuId=6162471548040&spm=a21n57.sem.item.1&utparam=%7B%7D&xxc=ad_ztc"
)
TAOBAO_CLEAN = "https://item.taobao.com/item.htm?id=903048350071&skuId=6162471548040"


def test_normalize_url_preserves_item_id_and_strips_tracking_params():
    assert normalize_url(TAOBAO_TRACKED) == normalize_url(TAOBAO_CLEAN)
    assert "id=903048350071" in normalize_url(TAOBAO_TRACKED)
    other = "https://item.taobao.com/item.htm?id=111111111111&skuId=6162471548040"
    assert normalize_url(TAOBAO_TRACKED) != normalize_url(other)


def test_dedupe_key_uses_query_id_instead_of_generic_path():
    first = make_dedupe_key(
        "single_url", "item.taobao.com:903048350071", TAOBAO_TRACKED, "商品"
    )
    second = make_dedupe_key(
        "single_url", "item.taobao.com:111111111111", "https://item.taobao.com/item.htm?id=111111111111", "商品"
    )
    assert first != second
    assert "903048350071" in first


def test_single_url_adapter_parses_json_ld_and_uses_query_id(monkeypatch):
    html = """
    <html><head>
      <script type="application/ld+json">
      {"@context":"https://schema.org","@type":"Product","name":"测试商品 A",
       "image":["https://img.example.com/a.jpg"],
       "offers":{"@type":"Offer","price":"99.50","priceCurrency":"CNY"}}
      </script>
    </head><body></body></html>
    """
    monkeypatch.setattr(crawl_adapter.httpx, "get", lambda *a, **k: _FakeResponse(html))
    items = crawl_adapter.single_url_adapter({"urls": [TAOBAO_TRACKED]}, 10, 5)
    assert len(items) == 1
    item = items[0]
    assert item.title == "测试商品 A"
    assert item.price_amount == Decimal("99.50")
    assert item.currency == "CNY"
    assert item.images == ["https://img.example.com/a.jpg"]
    assert item.source_item_id == "item.taobao.com:903048350071"


def test_single_url_adapter_rejects_unparseable_js_shell(monkeypatch):
    html = "<html><body><script>window.location.href='/login'</script></body></html>"
    monkeypatch.setattr(crawl_adapter.httpx, "get", lambda *a, **k: _FakeResponse(html))
    with pytest.raises(DomainError) as exc:
        crawl_adapter.single_url_adapter({"urls": [TAOBAO_TRACKED]}, 10, 5)
    assert exc.value.code == "PRODUCT_CRAWL_PARSE_FAILED"
