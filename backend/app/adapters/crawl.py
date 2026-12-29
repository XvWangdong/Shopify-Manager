from __future__ import annotations

import hashlib
import ipaddress
import os
import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

import httpx

from app.adapters.mcp import mcp_manager
from app.config import settings
from app.errors import DomainError


@dataclass
class FetchedItem:
    title: str
    source_url: str
    source_item_id: str | None = None
    price_amount: Decimal | None = None
    currency: str = "USD"
    category: str | None = None
    brand: str | None = None
    images: list[str] = field(default_factory=list)
    normalized_fields: dict[str, Any] = field(default_factory=dict)
    field_confidence: dict[str, Any] = field(default_factory=dict)
    confidence: Decimal = Decimal("0.900")
    raw: dict[str, Any] = field(default_factory=dict)


def _validate_public_url(url: str) -> None:
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", "URL 必须为合法的 http/https 地址", 400)
    host = (parsed.hostname or "").lower()
    if not host:
        raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", "URL 缺少主机名", 400)
    if host in {"localhost", "127.0.0.1", "0.0.0.0", "::1"} or host.endswith(".local") or host.endswith(".internal"):
        raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", "不允许抓取内网/本地地址", 400)
    try:
        ip = ipaddress.ip_address(host)
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", "不允许抓取内网/保留地址", 400)
    except ValueError:
        pass


def _parse_price(text: str) -> Decimal | None:
    match = re.search(r"(\d+(?:\.\d{1,4})?)", (text or "").replace(",", ""))
    return Decimal(match.group(1)) if match else None


def _meta_content(html: str, key: str) -> str | None:
    for tag in re.findall(r"<meta\b[^>]*>", html, flags=re.I | re.S):
        attr = re.search(
            r'(?:property|name)\s*=\s*["\']' + re.escape(key) + r'["\']', tag, flags=re.I
        )
        if not attr:
            continue
        content = re.search(r'content\s*=\s*["\']([^"\']*)["\']', tag, flags=re.I | re.S)
        if content:
            return content.group(1).strip()
    return None


def _extract_source_item_id(url: str) -> str:
    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    for key in ("id", "item_id", "product_id", "asin", "skuId", "sku_id"):
        values = query.get(key)
        if values and str(values[0]).strip():
            return f"{parsed.netloc.lower()}:{str(values[0]).strip()}"[:128]
    path_tail = [p for p in parsed.path.split("/") if p]
    if path_tail and path_tail[-1].lower() not in {
        "item.htm",
        "item.html",
        "index.html",
        "index.htm",
        "index.php",
        "detail",
        "product",
    }:
        return path_tail[-1][:128]
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]


def _json_ld_product(html: str) -> dict[str, Any] | None:
    import json

    for raw in re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html,
        flags=re.I | re.S,
    ):
        try:
            data = json.loads(raw.strip())
        except (TypeError, ValueError):
            continue
        candidates = data if isinstance(data, list) else [data]
        if isinstance(data, dict) and isinstance(data.get("@graph"), list):
            candidates.extend(data["@graph"])
        for node in candidates:
            if not isinstance(node, dict):
                continue
            node_type = node.get("@type")
            types = node_type if isinstance(node_type, list) else [node_type]
            if not any(str(t).lower() == "product" for t in types if t):
                continue
            offers = node.get("offers")
            if isinstance(offers, list):
                offers = offers[0] if offers else None
            images = node.get("image")
            if isinstance(images, str):
                images = [images]
            elif isinstance(images, dict):
                images = [images.get("url")] if images.get("url") else []
            elif isinstance(images, list):
                images = [x.get("url") if isinstance(x, dict) else x for x in images]
            else:
                images = []
            return {
                "title": node.get("name"),
                "price": offers.get("price") if isinstance(offers, dict) else None,
                "currency": offers.get("priceCurrency") if isinstance(offers, dict) else None,
                "images": [str(x) for x in images if x],
            }
    return None


def single_url_adapter(query: dict[str, Any], max_items: int, timeout_s: int) -> list[FetchedItem]:
    urls = query.get("urls")
    if not isinstance(urls, list) or not urls:
        raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", "query.urls 必须为非空数组", 400)
    items: list[FetchedItem] = []
    timeout = timeout_s or settings.crawler_timeout_s
    for raw_url in urls[:max_items]:
        url = str(raw_url)
        _validate_public_url(url)
        try:
            resp = httpx.get(
                url,
                timeout=timeout,
                follow_redirects=True,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                    ),
                    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                },
            )
            resp.raise_for_status()
            html = resp.text
        except DomainError:
            raise
        except Exception as exc:  # noqa: BLE001 - normalize network failures
            raise DomainError("PRODUCT_CRAWL_FETCH_FAILED", f"抓取失败：{exc}", 422) from exc

        ld = _json_ld_product(html) or {}
        title_match = re.search(r"<title[^>]*>(.*?)</title>", html, flags=re.I | re.S)
        og_title = _meta_content(html, "og:title")
        raw_title = og_title or ld.get("title") or (
            title_match.group(1).strip() if title_match and title_match.group(1) else ""
        )
        title = re.sub(r"\s+", " ", str(raw_title or "")).strip()[:512]
        price_raw = (
            _meta_content(html, "product:price:amount")
            or _meta_content(html, "og:price:amount")
            or _meta_content(html, "price")
            or ld.get("price")
        )
        price = _parse_price(str(price_raw)) if price_raw not in (None, "") else None
        currency = str(
            _meta_content(html, "product:price:currency") or ld.get("currency") or "USD"
        ).upper()[:3]
        og_image = _meta_content(html, "og:image")
        images = [og_image] if og_image else list(ld.get("images") or [])
        if not title and price is None and not images:
            raise DomainError(
                "PRODUCT_CRAWL_PARSE_FAILED",
                "页面未解析到商品信息（可能为登录/反爬/JS 渲染页面；当前单链接抓取仅支持静态 HTML 与 OG/JSON-LD 标签）",
                422,
            )
        item_id = _extract_source_item_id(url)
        items.append(
            FetchedItem(
                title=title or url,
                source_url=url,
                source_item_id=item_id,
                price_amount=price,
                currency=currency,
                images=images,
                normalized_fields={
                    "title": title or url,
                    "price_amount": str(price) if price is not None else None,
                    "currency": currency,
                    "images": images,
                },
                field_confidence={
                    "title": 0.95 if title else 0.0,
                    "price": 0.88 if price is not None else 0.0,
                    "images": 0.90 if images else 0.0,
                },
                confidence=Decimal("0.900"),
                raw={
                    "url": url,
                    "http_status": resp.status_code,
                    "title": title or url,
                    "price_amount": str(price) if price is not None else None,
                    "currency": currency,
                    "images": images,
                    "html_excerpt": html[:500],
                },
            )
        )
    return items


def _demo_items(
    source_type: str,
    query: dict[str, Any],
    max_items: int,
    default_confidences: list[str],
    *,
    count_limit: int,
    item_prefix: str,
) -> list[FetchedItem]:
    keyword = str(query.get("keyword") or query.get("category") or item_prefix).strip() or item_prefix
    slug = re.sub(r"[^a-z0-9]+", "-", keyword.lower()).strip("-") or item_prefix
    count = max(1, min(max_items, count_limit))
    items: list[FetchedItem] = []
    for idx in range(count):
        i = idx + 1
        conf = Decimal(default_confidences[idx % len(default_confidences)])
        price = Decimal("19.99") + Decimal(idx * 5)
        title = f"{keyword.title()} Demo {i}"
        url = f"https://example.com/{source_type}/{slug}/{i}"
        category = query.get("category") or "Home"
        images = [f"https://cdn.example.com/{source_type}/{slug}/{i}.jpg"]
        items.append(
            FetchedItem(
                title=title[:512],
                source_url=url,
                source_item_id=f"{item_prefix}-demo-{slug}-{i}",
                price_amount=price,
                currency="USD",
                category=category,
                brand="DemoBrand",
                images=images,
                normalized_fields={
                    "title": title[:512],
                    "price_amount": str(price),
                    "currency": "USD",
                    "brand": "DemoBrand",
                    "category": category,
                    "images": images,
                },
                field_confidence={
                    "title": 0.96,
                    "price": 0.93,
                    "images": 0.90,
                    "category": 0.88,
                },
                confidence=conf,
                raw={
                    "demo": True,
                    "source_type": source_type,
                    "source_item_id": f"{item_prefix}-demo-{slug}-{i}",
                    "keyword": keyword,
                    "index": i,
                },
            )
        )
    return items


def _mcp_extract_items(data: Any, max_items: int) -> list[dict[str, Any]]:
    value = data
    if isinstance(value, dict):
        for key in ("items", "results", "data", "ads", "products", "list", "records", "rows"):
            nested = value.get(key)
            if isinstance(nested, list):
                value = nested
                break
        else:
            value = [value]
    if not isinstance(value, list):
        return []
    return [item for item in value[:max_items] if isinstance(item, dict)]


def _mcp_images(item: dict[str, Any]) -> list[str]:
    raw = (
        item.get("images")
        or item.get("image_url")
        or item.get("image")
        or item.get("thumbnail_url")
        or item.get("thumbnail")
        or item.get("picture")
    )
    if raw is None:
        return []
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, list):
        out: list[str] = []
        for entry in raw:
            if isinstance(entry, str):
                out.append(entry)
            elif isinstance(entry, dict):
                url = entry.get("url") or entry.get("src") or entry.get("image_url")
                if url:
                    out.append(str(url))
        return out
    return []


def _mcp_to_fetched_items(server: str, tool: str, data: Any, max_items: int) -> list[FetchedItem]:
    items: list[FetchedItem] = []
    for idx, raw in enumerate(_mcp_extract_items(data, max_items)):
        title = (
            raw.get("title")
            or raw.get("product_title")
            or raw.get("ad_title")
            or raw.get("headline")
            or raw.get("page_name")
            or raw.get("name")
            or raw.get("text")
            or f"{server} item {idx + 1}"
        )
        title = re.sub(r"\s+", " ", str(title)).strip()[:512]
        item_id_raw = (
            raw.get("id")
            or raw.get("ad_archive_id")
            or raw.get("asin")
            or raw.get("ad_id")
            or raw.get("product_id")
            or raw.get("sku")
        )
        source_item_id = str(item_id_raw) if item_id_raw not in (None, "") else None
        url = (
            raw.get("landing_page")
            or raw.get("landing_page_url")
            or raw.get("url")
            or raw.get("link")
            or raw.get("product_url")
            or raw.get("source_url")
            or raw.get("page_url")
            or f"https://mcp.example.com/{server}/{source_item_id or idx + 1}"
        )
        price_raw = raw.get("price_amount") or raw.get("price") or raw.get("priceValue") or raw.get("price_string")
        price = _parse_price(str(price_raw)) if price_raw not in (None, "") else None
        currency = str(raw.get("currency") or "USD").upper()[:3]
        brand = raw.get("brand") or raw.get("advertiser") or raw.get("page_name") or raw.get("seller")
        category = raw.get("category") or raw.get("category_name")
        images = _mcp_images(raw)
        try:
            confidence = Decimal(str(raw.get("confidence", "0.900")))
        except Exception:  # noqa: BLE001
            confidence = Decimal("0.900")
        if confidence > 1:
            confidence = confidence / 100
        confidence = max(Decimal("0"), min(Decimal("1"), confidence))
        items.append(
            FetchedItem(
                title=title,
                source_url=str(url),
                source_item_id=source_item_id,
                price_amount=price,
                currency=currency,
                category=str(category) if category else None,
                brand=str(brand) if brand else None,
                images=images,
                normalized_fields={
                    "title": title,
                    "price_amount": str(price) if price is not None else None,
                    "currency": currency,
                    "brand": brand,
                    "category": category,
                    "images": images,
                    "mcp_server": server,
                    "mcp_tool": tool,
                },
                field_confidence={"title": 0.92, "price": 0.88 if price is not None else 0.0, "images": 0.86 if images else 0.0},
                confidence=confidence,
                raw={"mcp": True, "server": server, "tool": tool, "item": raw},
            )
        )
    return items


def _mcp_filter_arguments(server: str, tool: str, desired: dict[str, Any]) -> dict[str, Any]:
    """Best-effort filter desired args by the tool's advertised input_schema."""
    try:
        tools = mcp_manager.list_tools_sync(server)
        info = next((t for t in tools if t.name == tool), None)
        schema = (info.input_schema if info else None) or {}
        props = schema.get("properties") if isinstance(schema, dict) else None
        if isinstance(props, dict) and props:
            filtered = {key: value for key, value in desired.items() if key in props}
            return filtered or desired
    except Exception:  # noqa: BLE001 - schema discovery failure should not block the call
        pass
    return desired


def _mcp_meta_ad_library(query: dict[str, Any], max_items: int) -> list[FetchedItem]:
    if not mcp_manager.is_configured("meta_ads"):
        return []
    tool = str(os.getenv("MCP_META_ADS_LIBRARY_TOOL", "ads_library_search"))
    desired: dict[str, Any] = {
        "query": query.get("keyword") or query.get("q") or "",
        "keyword": query.get("keyword") or query.get("q") or "",
        "limit": max_items,
    }
    for key in (
        "country",
        "language",
        "advertiser_page",
        "landing_page",
        "active_days_min",
        "creative_type",
        "sort",
        "category",
    ):
        if query.get(key) not in (None, "", []):
            desired[key] = query[key]
    arguments = _mcp_filter_arguments("meta_ads", tool, desired)
    result = mcp_manager.call_tool_sync("meta_ads", tool, arguments)
    return _mcp_to_fetched_items("meta_ads", tool, result.get("data"), max_items)


def _mcp_sellersprite(query: dict[str, Any], max_items: int) -> list[FetchedItem]:
    if not mcp_manager.is_configured("sellersprite"):
        return []
    asins = query.get("asins") or []
    if isinstance(asins, str):
        asins = [asins]
    if asins:
        tool = str(
            os.getenv(
                "MCP_SELLERSPRITE_ASIN_TOOL",
                "asin.list" if len(asins) > 1 else "asin.detail",
            )
        )
    else:
        tool = str(os.getenv("MCP_SELLERSPRITE_TOOL", "product_research"))
    desired: dict[str, Any] = {"limit": max_items}
    if asins:
        desired["asins"] = asins
        desired["asin"] = asins[0]
    for key in (
        "keyword",
        "category",
        "marketplace",
        "price_min",
        "price_max",
        "monthly_sales_min",
        "bsr_max",
        "page",
    ):
        if query.get(key) not in (None, "", []):
            desired[key] = query[key]
    arguments = _mcp_filter_arguments("sellersprite", tool, desired)
    result = mcp_manager.call_tool_sync("sellersprite", tool, arguments)
    return _mcp_to_fetched_items("sellersprite", tool, result.get("data"), max_items)


def meta_ad_library_adapter(query: dict[str, Any], max_items: int, timeout_s: int) -> list[FetchedItem]:
    if mcp_manager.is_configured("meta_ads"):
        # Configured MCP takes precedence; an empty result must surface via
        # PRODUCT_META_EMPTY_SUSPECTED instead of being replaced with demo data.
        return _mcp_meta_ad_library(query, max_items)
    return _demo_items(
        "meta_ad_library",
        query,
        max_items,
        ["0.940", "0.910", "0.620", "0.950"],
        count_limit=4,
        item_prefix="meta",
    )


def sellersprite_adapter(query: dict[str, Any], max_items: int, timeout_s: int) -> list[FetchedItem]:
    if mcp_manager.is_configured("sellersprite"):
        return _mcp_sellersprite(query, max_items)
    return _demo_items(
        "sellersprite",
        query,
        max_items,
        ["0.920", "0.880"],
        count_limit=2,
        item_prefix="sellersprite",
    )


def competitor_list_page_adapter(query: dict[str, Any], max_items: int, timeout_s: int) -> list[FetchedItem]:
    urls = query.get("urls")
    if not isinstance(urls, list) or not urls:
        raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", "query.urls 必须为非空数组", 400)
    items: list[FetchedItem] = []
    for url in [str(u) for u in urls[:max_items]]:
        _validate_public_url(url)
        tail = [p for p in urlparse(url).path.split("/") if p]
        title = (tail[-1].replace("-", " ").replace("_", " ").title() if tail else "Competitor Item")[:512]
        items.append(
            FetchedItem(
                title=title,
                source_url=url,
                source_item_id=None,
                price_amount=None,
                currency="USD",
                normalized_fields={"title": title},
                field_confidence={"title": 0.78},
                confidence=Decimal("0.780"),
                raw={"demo": True, "source_type": "competitor_list_page", "url": url, "title": title},
            )
        )
    return items


AdapterFn = Callable[[dict[str, Any], int, int], list[FetchedItem]]

ADAPTERS: dict[str, AdapterFn] = {
    "single_url": single_url_adapter,
    "meta_ad_library": meta_ad_library_adapter,
    "sellersprite": sellersprite_adapter,
    "competitor_list_page": competitor_list_page_adapter,
}


def get_adapter(source_type: str) -> AdapterFn:
    adapter = ADAPTERS.get(source_type)
    if adapter is None:
        raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", f"不支持的来源类型：{source_type}", 400)
    return adapter


def register_adapter(source_type: str, adapter: AdapterFn) -> None:
    ADAPTERS[source_type] = adapter
