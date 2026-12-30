from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
from dataclasses import dataclass, field
from decimal import Decimal
from html.parser import HTMLParser
from typing import Any, Callable
from urllib.parse import parse_qs, urljoin, urlparse

import httpx

from app.adapters.llm import parse_product_page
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


_META_KEYS = (
    "description",
    "keywords",
    "og:title",
    "og:description",
    "og:image",
    "og:image:url",
    "og:site_name",
    "og:type",
    "twitter:title",
    "twitter:description",
    "twitter:image",
    "product:price:amount",
    "product:price:currency",
    "og:price:amount",
    "og:price:currency",
    "price",
    "currency",
)


class _HTMLPageParser(HTMLParser):
    _SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "head"}
    _BLOCK_TAGS = {
        "p",
        "div",
        "li",
        "tr",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "br",
        "section",
        "article",
        "td",
        "th",
        "dd",
        "dt",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._parts: list[str] = []
        self.image_srcs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if tag == "img":
            attr_map = {str(k or "").lower(): str(v or "") for k, v in attrs}
            src = (
                attr_map.get("src")
                or attr_map.get("data-src")
                or attr_map.get("data-original")
                or attr_map.get("data-lazy-src")
                or attr_map.get("data-url")
            )
            if src:
                self.image_srcs.append(src)
            alt = attr_map.get("alt")
            if alt:
                self._parts.append(f" {alt} ")
        elif tag in self._BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self._SKIP_TAGS:
            if self._skip_depth:
                self._skip_depth -= 1
            return
        if self._skip_depth:
            return
        if tag in self._BLOCK_TAGS:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0 and data:
            self._parts.append(data)

    def text(self) -> str:
        raw = "".join(self._parts)
        lines = [re.sub(r"[ \t\r\f\v]+", " ", line).strip() for line in raw.splitlines()]
        return "\n".join(line for line in lines if line)


def _iter_json_ld_nodes(data: Any) -> list[dict[str, Any]]:
    nodes: list[dict[str, Any]] = []
    items = data if isinstance(data, list) else [data]
    for node in items:
        if not isinstance(node, dict):
            continue
        nodes.append(node)
        graph = node.get("@graph")
        if isinstance(graph, list):
            nodes.extend(x for x in graph if isinstance(x, dict))
    return nodes


def _extract_json_ld(html: str) -> list[dict[str, Any]]:
    nodes: list[dict[str, Any]] = []
    for raw in re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html,
        flags=re.I | re.S,
    ):
        try:
            data = json.loads(raw.strip())
        except (TypeError, ValueError):
            continue
        nodes.extend(_iter_json_ld_nodes(data))
    return nodes[:8]


def _json_ld_product(nodes: list[dict[str, Any]]) -> dict[str, Any]:
    for node in nodes:
        node_type = node.get("@type")
        types = node_type if isinstance(node_type, list) else [node_type]
        if not any(str(t).lower() == "product" for t in types if t):
            continue
        offers = node.get("offers")
        if isinstance(offers, list):
            offers = offers[0] if offers else None
        price = None
        currency = None
        if isinstance(offers, dict):
            price = offers.get("price") or offers.get("lowPrice") or offers.get("highPrice")
            currency = offers.get("priceCurrency")
        brand = node.get("brand")
        if isinstance(brand, dict):
            brand = brand.get("name")
        images = node.get("image")
        if isinstance(images, str):
            images = [images]
        elif isinstance(images, dict):
            images = [images.get("url") or images.get("contentUrl")] if images.get("url") or images.get("contentUrl") else []
        elif isinstance(images, list):
            images = [x.get("url") if isinstance(x, dict) else x for x in images]
        else:
            images = []
        return {
            "title": node.get("name"),
            "price": price,
            "currency": currency,
            "images": [str(x) for x in images if x],
            "description": node.get("description"),
            "brand": brand,
            "category": node.get("category"),
        }
    return {}


def _normalize_image_url(value: Any, base_url: str) -> str | None:
    if isinstance(value, dict):
        value = value.get("url") or value.get("src") or value.get("contentUrl")
    if not isinstance(value, str):
        return None
    src = value.strip()
    if not src or src.startswith("data:"):
        return None
    if src.startswith("//"):
        src = "https:" + src
    absolute = urljoin(base_url, src)
    parsed = urlparse(absolute)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return absolute


def _normalize_images(values: Any, base_url: str, limit: int = 8) -> list[str]:
    if not isinstance(values, (list, tuple)):
        values = [values]
    out: list[str] = []
    for value in values:
        url = _normalize_image_url(value, base_url)
        if url and url not in out:
            out.append(url)
        if len(out) >= limit:
            break
    return out


def _extract_page_info(
    url: str,
    html: str,
    *,
    status_code: int | None = None,
    final_url: str | None = None,
    fallback_text: str | None = None,
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    meta: dict[str, str] = {}
    for key in _META_KEYS:
        value = _meta_content(html, key)
        if value:
            meta[key] = value
    if extra_meta:
        for key, value in extra_meta.items():
            if value not in (None, ""):
                meta.setdefault(str(key), str(value))
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html, flags=re.I | re.S)
    title = re.sub(r"\s+", " ", title_match.group(1)).strip() if title_match and title_match.group(1) else ""
    if not title:
        title = str(meta.get("og:title") or meta.get("twitter:title") or "").strip()
    text = ""
    image_candidates: list[Any] = []
    nodes: list[dict[str, Any]] = []
    if html:
        parser = _HTMLPageParser()
        try:
            parser.feed(html)
        except Exception:  # noqa: BLE001 - malformed HTML should not fail the crawl
            pass
        text = parser.text()
        image_candidates.extend(parser.image_srcs[:40])
        nodes = _extract_json_ld(html)
    if fallback_text:
        text = text or fallback_text
    ld = _json_ld_product(nodes)
    image_candidates = (
        list(ld.get("images") or [])
        + [meta.get("og:image"), meta.get("twitter:image")]
        + image_candidates
    )
    images = _normalize_images(image_candidates, final_url or url, limit=20)
    text = (text or "").strip()[: max(settings.llm_page_text_limit, 2000)]
    return {
        "url": url,
        "final_url": final_url or url,
        "http_status": status_code,
        "title": title,
        "meta": meta,
        "json_ld": nodes[:5],
        "text": text,
        "images": images,
    }


def _clean_title(value: Any, url: str) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()[:512]
    if not text:
        return ""
    lowered = text.lower()
    if lowered.startswith(("http://", "https://")) or lowered == url.strip().lower():
        return ""
    return text


def _coerce_price(value: Any) -> Decimal | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    price = _parse_price(str(value).replace(",", ""))
    if price is None or price < 0:
        return None
    return price


def _currency_code(value: Any, fallback: str = "USD") -> str:
    code = str(value or "").strip().upper()
    if re.fullmatch(r"[A-Z]{3}", code):
        return code
    return fallback


def _heuristic_product(page: dict[str, Any]) -> dict[str, Any]:
    ld = _json_ld_product(page.get("json_ld") or [])
    meta = page.get("meta") or {}
    url = str(page.get("url") or "")
    base_url = str(page.get("final_url") or url)
    raw_title = (
        ld.get("title")
        or meta.get("og:title")
        or meta.get("twitter:title")
        or page.get("title")
    )
    title = _clean_title(raw_title, url)
    price_raw = (
        ld.get("price")
        if ld.get("price") not in (None, "")
        else (
            meta.get("product:price:amount")
            or meta.get("og:price:amount")
            or meta.get("price")
        )
    )
    price = _coerce_price(price_raw)
    currency_raw = (
        ld.get("currency")
        or meta.get("product:price:currency")
        or meta.get("og:price:currency")
        or meta.get("currency")
    )
    description_raw = ld.get("description") or meta.get("og:description") or meta.get("description")
    description = str(description_raw or "").strip()[:2000] or None
    brand_raw = ld.get("brand") or meta.get("og:brand")
    brand = str(brand_raw).strip()[:128] if brand_raw else None
    category_raw = ld.get("category")
    category = str(category_raw).strip()[:128] if category_raw else None
    images = _normalize_images(
        list(ld.get("images") or []) + [meta.get("og:image"), meta.get("twitter:image")],
        base_url,
        limit=8,
    )
    if not images:
        images = _normalize_images(page.get("images") or [], base_url, limit=5)
    structured = bool(ld)
    confidence = Decimal("0.880") if structured else Decimal("0.780")
    return {
        "title": title,
        "price": price,
        "currency": _currency_code(currency_raw, "USD"),
        "images": images,
        "brand": brand,
        "category": category,
        "description": description,
        "specs": {},
        "confidence": confidence,
        "structured": structured,
    }


def _llm_product(raw: dict[str, Any], page: dict[str, Any]) -> dict[str, Any]:
    url = str(page.get("url") or "")
    base_url = str(page.get("final_url") or url)
    specs_raw = raw.get("specs")
    specs: dict[str, str] = {}
    if isinstance(specs_raw, dict):
        for key, value in list(specs_raw.items())[:30]:
            if key in (None, "") or value in (None, ""):
                continue
            if isinstance(value, (dict, list)):
                value = json.dumps(value, ensure_ascii=False, default=str)
            specs[str(key)[:64]] = str(value)[:256]
    try:
        confidence = Decimal(str(raw.get("confidence", "0.850")))
    except Exception:  # noqa: BLE001
        confidence = Decimal("0.850")
    confidence = max(Decimal("0"), min(Decimal("1"), confidence))
    brand_raw = raw.get("brand")
    category_raw = raw.get("category")
    description_raw = raw.get("description")
    return {
        "title": _clean_title(raw.get("title"), url),
        "price": _coerce_price(raw.get("price_amount")),
        "currency": _currency_code(raw.get("currency"), ""),
        "images": _normalize_images(raw.get("images") or [], base_url, limit=8),
        "brand": str(brand_raw).strip()[:128] if brand_raw else None,
        "category": str(category_raw).strip()[:128] if category_raw else None,
        "description": str(description_raw).strip()[:2000] or None,
        "specs": specs,
        "confidence": confidence,
    }


def _cap_confidence(value: Decimal, product: dict[str, Any]) -> Decimal:
    signals = sum(
        1
        for flag in (
            product.get("price") is not None,
            bool(product.get("images")),
            bool(product.get("description")),
            bool(product.get("specs")),
            bool(product.get("brand")),
            bool(product.get("category")),
        )
        if flag
    )
    if signals == 0:
        return min(value, Decimal("0.500"))
    if product.get("price") is None and not product.get("images"):
        return min(value, Decimal("0.750"))
    return value


def _has_concrete_product(product: dict[str, Any]) -> bool:
    if not product.get("title"):
        return False
    return any(
        [
            product.get("price") is not None,
            bool(product.get("images")),
            bool(product.get("description")),
            bool(product.get("specs")),
            bool(product.get("brand")),
            bool(product.get("category")),
        ]
    )


def _fetch_with_httpx(url: str, timeout: int) -> dict[str, Any]:
    resp = httpx.get(
        url,
        timeout=timeout,
        follow_redirects=True,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        },
    )
    resp.raise_for_status()
    final_url = str(getattr(resp, "url", "") or url)
    return {
        "html": resp.text,
        "status_code": resp.status_code,
        "final_url": final_url,
        "fetched_via": "httpx",
    }


def _collect_firecrawl_payload(node: Any, out: dict[str, Any], depth: int = 0) -> None:
    if depth > 6:
        return
    if isinstance(node, dict):
        for key in ("html", "rawHtml", "raw_html"):
            value = node.get(key)
            if isinstance(value, str) and value.strip() and not out["html"]:
                out["html"] = value
        for key in ("markdown", "content", "text"):
            value = node.get(key)
            if (
                isinstance(value, str)
                and value.strip()
                and not out["markdown"]
                and "<html" not in value[:500].lower()
            ):
                out["markdown"] = value
        metadata = node.get("metadata")
        if isinstance(metadata, dict) and not out["metadata"]:
            out["metadata"] = metadata
        for value in node.values():
            if isinstance(value, (dict, list)):
                _collect_firecrawl_payload(value, out, depth + 1)
    elif isinstance(node, list):
        for item in node:
            if isinstance(item, (dict, list)):
                _collect_firecrawl_payload(item, out, depth + 1)


def _fetch_with_firecrawl(url: str) -> dict[str, Any] | None:
    if not mcp_manager.is_configured("firecrawl"):
        return None
    try:
        tool = os.getenv("MCP_FIRECRAWL_SCRAPE_TOOL", "firecrawl_scrape")
        result = mcp_manager.call_tool_sync(
            "firecrawl", tool, {"url": url, "formats": ["html", "markdown"]}
        )
        out: dict[str, Any] = {"html": "", "markdown": "", "metadata": {}}
        _collect_firecrawl_payload(result.get("data"), out)
        if not out["html"] and not out["markdown"]:
            return None
        metadata = out["metadata"] if isinstance(out["metadata"], dict) else {}
        return {
            "html": out["html"],
            "fallback_text": out["markdown"],
            "metadata": metadata,
            "status_code": metadata.get("statusCode") or metadata.get("status_code") or 200,
            "final_url": metadata.get("sourceURL") or metadata.get("url") or url,
            "fetched_via": "firecrawl",
        }
    except Exception:  # noqa: BLE001 - MCP scrape failure falls back to direct HTTP
        return None


def _firecrawl_extra_meta(metadata: dict[str, Any]) -> dict[str, Any]:
    extra: dict[str, Any] = {}
    if metadata.get("title"):
        extra["og:title"] = metadata["title"]
    if metadata.get("description"):
        extra["og:description"] = metadata["description"]
    og_image = metadata.get("ogImage") or metadata.get("og:image") or metadata.get("image")
    if isinstance(og_image, list):
        og_image = og_image[0] if og_image else None
    if og_image:
        extra["og:image"] = og_image
    return extra


def single_url_adapter(query: dict[str, Any], max_items: int, timeout_s: int) -> list[FetchedItem]:
    urls = query.get("urls")
    if not isinstance(urls, list) or not urls:
        raise DomainError("PRODUCT_CRAWL_SOURCE_INVALID", "query.urls 必须为非空数组", 400)
    items: list[FetchedItem] = []
    timeout = timeout_s or settings.crawler_timeout_s
    for raw_url in urls[:max_items]:
        url = str(raw_url)
        _validate_public_url(url)
        fetched = _fetch_with_firecrawl(url)
        if fetched is None:
            try:
                fetched = _fetch_with_httpx(url, timeout)
            except DomainError:
                raise
            except Exception as exc:  # noqa: BLE001 - normalize network failures
                raise DomainError("PRODUCT_CRAWL_FETCH_FAILED", f"抓取失败：{exc}", 422) from exc
        html = str(fetched.get("html") or "")
        metadata = fetched.get("metadata") if isinstance(fetched.get("metadata"), dict) else {}
        page = _extract_page_info(
            url,
            html,
            status_code=fetched.get("status_code"),
            final_url=fetched.get("final_url"),
            fallback_text=fetched.get("fallback_text"),
            extra_meta=_firecrawl_extra_meta(metadata),
        )
        page["fetched_via"] = fetched.get("fetched_via")

        llm_raw = parse_product_page(page)
        llm_not_product = isinstance(llm_raw, dict) and llm_raw.get("is_product") is False
        heuristic = _heuristic_product(page)
        llm_product = (
            _llm_product(llm_raw, page)
            if isinstance(llm_raw, dict) and not llm_not_product
            else None
        )
        if llm_product is not None:
            product = {
                "title": llm_product["title"] or heuristic["title"],
                "price": llm_product["price"]
                if llm_product["price"] is not None
                else heuristic["price"],
                "currency": llm_product["currency"] or heuristic["currency"],
                "images": llm_product["images"] or heuristic["images"],
                "brand": llm_product["brand"] or heuristic["brand"],
                "category": llm_product["category"] or heuristic["category"],
                "description": llm_product["description"] or heuristic["description"],
                "specs": llm_product["specs"],
                "confidence": llm_product["confidence"],
            }
            parser_used = "llm"
        else:
            if llm_not_product and not heuristic.get("structured"):
                raise DomainError(
                    "PRODUCT_CRAWL_PARSE_FAILED",
                    "LLM 判断该页面不是商品详情页（可能为登录/验证/列表页）",
                    422,
                )
            product = {
                "title": heuristic["title"],
                "price": heuristic["price"],
                "currency": heuristic["currency"],
                "images": heuristic["images"],
                "brand": heuristic["brand"],
                "category": heuristic["category"],
                "description": heuristic["description"],
                "specs": heuristic["specs"],
                "confidence": heuristic["confidence"],
            }
            parser_used = "heuristics"

        if not _has_concrete_product(product):
            raise DomainError(
                "PRODUCT_CRAWL_PARSE_FAILED",
                "页面未解析到商品具体信息（可能为登录/反爬/JS 渲染页；可配置 LLM_API_KEY 启用大模型解析，或启用 Firecrawl MCP）",
                422,
            )

        confidence = _cap_confidence(product["confidence"], product)
        title = product["title"]
        price = product["price"]
        currency = _currency_code(product["currency"], "USD")
        images = product["images"]
        brand = product["brand"]
        category = product["category"]
        description = product["description"]
        specs = product["specs"]
        fields = {
            "title": title,
            "price_amount": str(price) if price is not None else None,
            "currency": currency,
            "images": images,
            "brand": brand,
            "category": category,
            "description": description,
            "specs": specs,
        }
        item_id = _extract_source_item_id(url)
        items.append(
            FetchedItem(
                title=title,
                source_url=url,
                source_item_id=item_id,
                price_amount=price,
                currency=currency,
                category=category,
                brand=brand,
                images=images,
                normalized_fields=fields,
                field_confidence={
                    "title": 0.95 if title else 0.0,
                    "price": 0.90 if price is not None else 0.0,
                    "images": 0.90 if images else 0.0,
                    "brand": 0.85 if brand else 0.0,
                    "category": 0.85 if category else 0.0,
                    "description": 0.85 if description else 0.0,
                },
                confidence=confidence,
                raw={
                    "url": url,
                    "final_url": page.get("final_url"),
                    "http_status": page.get("http_status"),
                    "fetched_via": page.get("fetched_via"),
                    "parser": parser_used,
                    **fields,
                    "llm": llm_raw,
                    "page": {
                        "title": page.get("title"),
                        "meta": page.get("meta"),
                        "text_excerpt": str(page.get("text") or "")[:2000],
                        "images": list(page.get("images") or [])[:8],
                    },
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
