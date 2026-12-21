"""News retrieval behind a clean provider interface.

Default: RSS feeds from configurable Indian financial news sources (`RSS_FEEDS`).
Zero extra dependencies: parses standard RSS/Atom XML via `xml.etree.ElementTree`.
Never invents fake news articles when feeds are unreachable or unconfigured.
"""

from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass

import httpx

from backend.app.config import settings
from backend.app.registry import INDEX_BY_SYMBOL

logger = logging.getLogger(__name__)

# Reputable Indian financial RSS feeds (used only when RSS_FEEDS env var is empty
# AND network fetching is explicitly enabled).
DEFAULT_RSS_FEEDS: tuple[str, ...] = (
    "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
    "https://www.livemint.com/rss/markets",
    "https://www.moneycontrol.com/rss/marketreports.xml",
)


@dataclass
class NewsArticle:
    source: str
    title: str
    url: str
    published_at: str = ""
    snippet: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", " ", text or "").strip()


def _normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def deduplicate_articles(articles: list[NewsArticle]) -> list[NewsArticle]:
    """Deduplicate articles by canonical URL and normalized title."""
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    unique: list[NewsArticle] = []
    for art in articles:
        url_key = art.url.strip().lower().rstrip("/")
        title_key = _normalize_title(art.title)
        if not url_key or url_key in seen_urls or (title_key and title_key in seen_titles):
            continue
        seen_urls.add(url_key)
        if title_key:
            seen_titles.add(title_key)
        unique.append(art)
    return unique


def parse_rss_xml(xml_text: str, source_name: str) -> list[NewsArticle]:
    """Parse RSS 2.0 `<item>` or Atom `<entry>` XML into `NewsArticle` objects."""
    articles: list[NewsArticle] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        logger.warning("RSS XML parse failed for %s: %s", source_name, exc)
        return articles

    # RSS 2.0 items
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        desc = _strip_html(item.findtext("description") or "")
        if title and link:
            articles.append(
                NewsArticle(
                    source=source_name,
                    title=title,
                    url=link,
                    published_at=pub,
                    snippet=desc[:280],
                )
            )

    # Atom entries (if no RSS items found)
    if not articles:
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        for entry in root.findall(".//atom:entry", ns) or root.findall(".//entry"):
            title = (
                entry.findtext("atom:title", default="", namespaces=ns)
                or entry.findtext("title")
                or ""
            ).strip()
            link_el = entry.find("atom:link", ns)
            if link_el is None:
                link_el = entry.find("link")
            link = (link_el.attrib.get("href", "") if link_el is not None else "").strip()
            pub = (
                entry.findtext("atom:updated", default="", namespaces=ns)
                or entry.findtext("updated")
                or ""
            ).strip()
            summary = _strip_html(
                entry.findtext("atom:summary", default="", namespaces=ns)
                or entry.findtext("summary")
                or ""
            )
            if title and link:
                articles.append(
                    NewsArticle(
                        source=source_name,
                        title=title,
                        url=link,
                        published_at=pub,
                        snippet=summary[:280],
                    )
                )
    return articles


def match_articles_for_sector(
    articles: list[NewsArticle],
    symbol: str,
    max_items: int = 5,
) -> list[NewsArticle]:
    """Rank and filter articles matching a sector's registry keywords.

    Uses word-boundary regex matching so short tickers/words like 'hal', 'bel',
    or 'ev' do not false-match inside unrelated words (e.g., 'below', 'half').
    """
    meta = INDEX_BY_SYMBOL.get(symbol.upper())
    if not meta:
        return []
    keywords = [kw.lower() for kw in meta.keywords] + [meta.name.lower()]
    patterns = [re.compile(rf"\b{re.escape(kw)}\b") for kw in keywords]
    scored: list[tuple[int, NewsArticle]] = []
    for art in deduplicate_articles(articles):
        haystack = f"{art.title} {art.snippet}".lower()
        score = sum(1 for pat in patterns if pat.search(haystack))
        if score > 0:
            scored.append((score, art))
    scored.sort(key=lambda pair: -pair[0])
    return [art for _, art in scored[:max_items]]


class NewsProvider(ABC):
    """Abstract interface for retrieving same-day market news."""

    @abstractmethod
    def fetch_articles(self, trade_date: str) -> list[NewsArticle]:
        """Return candidate articles for `trade_date`."""


class StaticNewsProvider(NewsProvider):
    """Deterministic in-memory provider used by tests, evals, and offline runs."""

    def __init__(self, articles: list[NewsArticle] | None = None) -> None:
        self.articles = list(articles or [])

    def fetch_articles(self, trade_date: str) -> list[NewsArticle]:
        return deduplicate_articles(self.articles)


class RSSNewsProvider(NewsProvider):
    """Fetches and parses configured RSS feeds with graceful degradation."""

    def __init__(
        self,
        feed_urls: list[str] | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        if feed_urls is not None:
            self.feed_urls = feed_urls
        elif settings.rss_feeds.strip():
            self.feed_urls = [u.strip() for u in settings.rss_feeds.split(",") if u.strip()]
        else:
            self.feed_urls = []
        self._http_client = http_client

    @staticmethod
    def _source_from_url(url: str) -> str:
        lower = url.lower()
        if "economictimes" in lower:
            return "Economic Times"
        if "livemint" in lower:
            return "Mint"
        if "moneycontrol" in lower:
            return "Moneycontrol"
        if "business-standard" in lower:
            return "Business Standard"
        return url.split("/")[2] if "://" in url else "RSS Feed"

    def fetch_articles(self, trade_date: str) -> list[NewsArticle]:
        if not self.feed_urls:
            return []
        collected: list[NewsArticle] = []
        headers = {"User-Agent": "MarketTea/0.1 (+https://github.com/market-tea)"}
        for url in self.feed_urls:
            source = self._source_from_url(url)
            try:
                if self._http_client is not None:
                    resp = self._http_client.get(url, headers=headers)
                else:
                    with httpx.Client(timeout=8.0, follow_redirects=True) as client:
                        resp = client.get(url, headers=headers)
                resp.raise_for_status()
                collected.extend(parse_rss_xml(resp.text, source))
            except Exception as exc:
                logger.warning("RSS feed %s failed (%s); skipping.", url, type(exc).__name__)
        return deduplicate_articles(collected)


def get_news_provider() -> NewsProvider:
    """Return configured RSS provider (empty list when offline/unconfigured)."""
    return RSSNewsProvider()
