from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.adapters import crawl as crawl_adapter
from app.adapters import llm as llm_adapter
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


def test_single_url_adapter_rejects_url_only_title_page(monkeypatch):
    html = """
    <html><head>
      <title>https://item.taobao.com/item.htm?id=903048350071</title>
      <meta property="og:title" content="https://item.taobao.com/item.htm?id=903048350071">
    </head><body><div>请登录后查看</div></body></html>
    """
    monkeypatch.setattr(crawl_adapter.httpx, "get", lambda *a, **k: _FakeResponse(html))
    with pytest.raises(DomainError) as exc:
        crawl_adapter.single_url_adapter({"urls": [TAOBAO_TRACKED]}, 10, 5)
    assert exc.value.code == "PRODUCT_CRAWL_PARSE_FAILED"


def test_single_url_adapter_uses_llm_to_parse_generic_page(monkeypatch):
    html = """
    <html><head><title>品牌商城</title></head>
    <body>
      <h1>Organic Protein Powder</h1>
      <p>Net Wt 500g, vanilla flavor</p>
      <img data-src="/img/p1.jpg" alt="protein powder">
    </body></html>
    """
    captured: dict = {}

    def fake_llm(page):
        captured["page"] = page
        return {
            "is_product": True,
            "title": "Organic Protein Powder",
            "price_amount": "29.90",
            "currency": "CNY",
            "brand": "DemoBrand",
            "category": "Health",
            "description": "Vanilla flavor protein powder 500g",
            "images": ["https://shop.example.com/img/p1.jpg"],
            "specs": {"净含量": "500g"},
            "confidence": 0.91,
        }

    monkeypatch.setattr(crawl_adapter.httpx, "get", lambda *a, **k: _FakeResponse(html))
    monkeypatch.setattr(crawl_adapter, "parse_product_page", fake_llm)
    url = "https://shop.example.com/item/123"
    items = crawl_adapter.single_url_adapter({"urls": [url]}, 10, 5)

    page = captured["page"]
    assert "Organic Protein Powder" in page["text"]
    assert "https://shop.example.com/img/p1.jpg" in page["images"]
    assert page["fetched_via"] == "httpx"

    assert len(items) == 1
    item = items[0]
    assert item.title == "Organic Protein Powder"
    assert item.price_amount == Decimal("29.90")
    assert item.currency == "CNY"
    assert item.brand == "DemoBrand"
    assert item.category == "Health"
    assert item.images == ["https://shop.example.com/img/p1.jpg"]
    assert item.normalized_fields["description"] == "Vanilla flavor protein powder 500g"
    assert item.normalized_fields["specs"] == {"净含量": "500g"}
    assert item.raw["parser"] == "llm"
    assert item.confidence == Decimal("0.91")


def test_single_url_adapter_rejects_when_llm_says_not_product(monkeypatch):
    html = "<html><head><title>店铺首页</title></head><body><p>Welcome to our store</p></body></html>"
    monkeypatch.setattr(crawl_adapter.httpx, "get", lambda *a, **k: _FakeResponse(html))
    monkeypatch.setattr(
        crawl_adapter, "parse_product_page", lambda page: {"is_product": False}
    )
    with pytest.raises(DomainError) as exc:
        crawl_adapter.single_url_adapter({"urls": ["https://shop.example.com/"]}, 10, 5)
    assert exc.value.code == "PRODUCT_CRAWL_PARSE_FAILED"
    assert "不是商品详情页" in exc.value.message


def test_single_url_adapter_parses_open_graph_fallback(monkeypatch):
    html = """
    <html><head>
      <title>Portable Blender</title>
      <meta property="og:title" content="Portable Blender 400ml">
      <meta property="og:image" content="https://cdn.example.com/blender.jpg">
      <meta property="product:price:amount" content="19.99">
      <meta property="product:price:currency" content="USD">
      <meta name="description" content="USB rechargeable portable blender">
    </head><body></body></html>
    """
    monkeypatch.setattr(crawl_adapter.httpx, "get", lambda *a, **k: _FakeResponse(html))
    items = crawl_adapter.single_url_adapter({"urls": ["https://shop.example.com/blender"]}, 10, 5)
    item = items[0]
    assert item.title == "Portable Blender 400ml"
    assert item.price_amount == Decimal("19.99")
    assert item.images == ["https://cdn.example.com/blender.jpg"]
    assert item.raw["parser"] == "heuristics"
    assert item.confidence == Decimal("0.78")


def test_llm_parse_product_page_calls_openai_compatible_api(monkeypatch):
    fake_settings = SimpleNamespace(
        llm_stub=False,
        llm_api_key="test-key",
        llm_base_url="https://llm.example.com/v1",
        llm_model="demo-model",
        llm_timeout_s=30,
    )
    monkeypatch.setattr(llm_adapter, "settings", fake_settings)
    captured: dict = {}

    class _FakeLLMResponse:
        status_code = 200
        text = ""

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": '```json\n{"is_product": true, "title": "Demo"}\n```'
                        }
                    }
                ]
            }

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return _FakeLLMResponse()

    monkeypatch.setattr(llm_adapter.httpx, "post", fake_post)
    result = llm_adapter.parse_product_page({"url": "https://shop.example.com/p/1", "text": "Demo"})
    assert result == {"is_product": True, "title": "Demo"}
    assert captured["url"] == "https://llm.example.com/v1/chat/completions"
    assert captured["kwargs"]["headers"]["Authorization"] == "Bearer test-key"
    assert captured["kwargs"]["json"]["model"] == "demo-model"
