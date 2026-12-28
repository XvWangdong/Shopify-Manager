from __future__ import annotations

import hashlib
import ipaddress
import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Callable, Sequence
from urllib.parse import urlparse

import httpx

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
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", "URL 必须为合法的 http/https 地址", 400)
    host = parsed.hostname or ""
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local"):
        raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", "不允许抓取内网/本地地址", 400)
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", "不允许抓取内网/保留地址", 400)
    except ValueError:
        pass


def _parse_price(text: str) -> Decimal | None:
    match = re.search(r"(\d+(?:\.\d{1,2})?)", text.replace(",", ""))
    return Decimal(match.group(1)) if match else None


def single_url_adapter(query: dict[str, Any], max_items: int, timeout_s: int) -> list[FetchedItem]:
    urls = query.get("urls") or []
    if not isinstance(urls, list) or not urls:
        raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", "query.urls 必须为非空数组", 400)
    items: list[FetchedItem] = []
    for url in urls[:max_items]:
        _validate_public_url(url)
        try:
            resp = httpx.get(
                url,
                timeout=timeout_s,
                follow_redirects=True,
                headers={"User-Agent": "ShopifyManagerBot/0.1 (+dev)"},
            )
            resp.raise_for_status()
            html = resp.text
        except httpx.HTTPError as exc:
            raise DomainError("PRODUCT_CRAWL_FETCH_FAILED", f"抓取失败：{exc}", 422) from exc
        title_match = re.search(r"<title[^>]*>(.*?)</title>", html, flags=re.I | re.S)
        og_title = re.search(r'property=["\']og:title["\']\s+content=["\']([^"\']+)', html, flags=re.I)
        title = (og_title.group(1) if og_title else (title_match.group(1) if title_match else url)).strip()
        price_match = re.search(
            r'(?:product:price:amount|price)["\']?\s*(?:content|value)=["\']([^"\']+)', html, flags=re.I
        )
        price = _parse_price(price_match.group(1)) if price_match else None
        og_image = re.search(r'property=["\']og:image["\']\s+content=["\']([^"\']+)', html, flags=re.I)
        images = [og_image.group(1)] if og_image else []
        path_tail = [p for p in urlparse(url).path.split("/") if p]
        item_id = path_tail[-1] if path_tail else hashlib.sha1(url.encode()).hexdigest()[:12]
        items.append(
            FetchedItem(
                title=title[:512],
                source_url=url,
                source_item_id=item_id,
                price_amount=price,
                images=images,
                normalized_fields={"title": title[:512], "price_amount": str(price) if price is not None else None},
                field_confidence={"title": 0.95, "price": 0.88 if price is not None else 0.0},
                confidence=Decimal("0.900"),
                raw={"html_excerpt": html[:200]},
            )
        )
    return items


def _demo_items(
    source_type: str, query: dict[str, Any], max_items: int, prefix: str, confidences: Sequence[str]
) -> list[FetchedItem]:
    keyword = str(query.get("keyword") or query.get("category") or prefix).strip()
    slug = re.sub(r"[^a-z0-9]+", "-", keyword.lower()).strip("-") or prefix
    count = max(1, min(max_items, 4))
    items: list[FetchedItem] = []
    for idx in range(count):
        conf = Decimal(confidences[idx % len(confidences)])
        price = Decimal("19.99") + Decimal(idx * 5)
        title = f"{keyword.title()} Demo {idx + 1}"
        url = f"https://example.com/{source_type}/{slug}/{idx + 1}"
        items.append(
            FetchedItem(
                title=title,
                source_url=url,
                source_item_id=f"{source_type}-demo-{slug}-{idx + 1}",
                price_amount=price,
                category=query.get("category") or "Home",
                brand="DemoBrand",
                images=[f"https://cdn.example.com/{source_type}/{slug}/{idx + 1}.jpg"],
                normalized_fields={
                    "title": title,
                    "price_amount": str(price),
                    "brand": "DemoBrand",
                    "category": query.get("category") or "Home",
                },
                field_confidence={"title": 0.96, "price": 0.93, "images": 0.90, "category": 0.88},
                confidence=conf,
                raw={"demo": True, "source_type": source_type},
            )
        )
    return items


def meta_ad_library_adapter(query: dict[str, Any], max_items: int, timeout_s: int) -> list[FetchedItem]:
    return _demo_items("meta_ad_library", query, max_items, "meta", ["0.940", "0.910", "0.620", "0.950"])


def sellersprite_adapter(query: dict[str, Any], max_items: int, timeout_s: int) -> list[FetchedItem]:
    return _demo_items("sellersprite", query, max_items, "sellersprite", ["0.920", "0.880"])


def competitor_list_page_adapter(query: dict[str, Any], max_items: int, timeout_s: int) -> list[FetchedItem]:
    urls = query.get("urls") or []
    if not isinstance(urls, list) or not urls:
        raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", "query.urls 必须为非空数组", 400)
    items: list[FetchedItem] = []
    for url in urls[:max_items]:
        _validate_public_url(url)
        tail = [p for p in urlparse(url).path.split("/") if p]
        title = (tail[-1].replace("-", " ").title() if tail else "Competitor Item")[:512]
        items.append(
            FetchedItem(
                title=title,
                source_url=url,
                source_item_id=None,
                price_amount=None,
                normalized_fields={"title": title},
                field_confidence={"title": 0.80},
                confidence=Decimal("0.780"),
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
