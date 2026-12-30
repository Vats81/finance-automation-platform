"""Reading the public web: a search API and a cautious page reader.

The reader only fetches public addresses on ports 80 and 443, honours robots.txt, keeps to a size limit
and refuses platforms whose terms forbid automated reading.
"""

import asyncio
import ipaddress
import re
import socket
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from app.growth.domain.rules import EMAIL_RE

AGENT = "FinverloResearchBot/1.0 (+https://www.finverlo.com)"
BLOCKED = (
    "linkedin.com",
    "facebook.com",
    "instagram.com",
    "twitter.com",
    "x.com",
    "justdial.com",
    "indiamart.com",
    "sulekha.com",
    "youtube.com",
    "whatsapp.com",
    "google.com",
    "indeed.com",
    "naukri.com",
    "glassdoor.com",
)
_MAX_BYTES = 1_500_000


class WebError(Exception):
    pass


@dataclass
class Page:
    url: str
    title: str = ""
    site_name: str = ""
    text: str = ""
    emails: list[str] = field(default_factory=list)
    links: list[tuple[str, str]] = field(default_factory=list)  # (absolute url, label)


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str


def is_blocked(host: str) -> bool:
    host = host.lower().removeprefix("www.")
    return any(host == d or host.endswith("." + d) for d in BLOCKED)


class _Reader(HTMLParser):
    def __init__(self, base: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base = base
        self.title = ""
        self.site_name = ""
        self.parts: list[str] = []
        self.links: list[tuple[str, str]] = []
        self.mails: list[str] = []
        self._skip = 0
        self._in_title = False
        self._href: str | None = None
        self._label: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag in ("script", "style", "noscript", "svg"):
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag == "meta" and values.get("property") == "og:site_name":
            self.site_name = (values.get("content") or "").strip()
        elif tag == "a" and values.get("href"):
            href = values["href"] or ""
            if href.lower().startswith("mailto:"):
                self.mails.append(href[7:].split("?")[0])
            else:
                self._href, self._label = urljoin(self.base, href), []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript", "svg"):
            self._skip = max(0, self._skip - 1)
        elif tag == "title":
            self._in_title = False
        elif tag == "a" and self._href:
            self.links.append((self._href, " ".join(self._label).strip()))
            self._href = None
        elif tag in ("p", "div", "li", "h1", "h2", "h3", "h4", "tr", "br"):
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        if self._in_title:
            self.title += data
            return
        if data.strip():
            self.parts.append(data.strip() + " ")
            if self._href:
                self._label.append(data.strip())


def parse_page(url: str, html: str) -> Page:
    reader = _Reader(url)
    reader.feed(html)
    text = re.sub(r"[ \t]+", " ", "".join(reader.parts))
    text = re.sub(r"\s*\n\s*", "\n", text).strip()
    emails: list[str] = []
    for candidate in [*reader.mails, *EMAIL_RE.findall(text)]:
        address = candidate.strip().strip(".").lower()
        if (
            EMAIL_RE.fullmatch(address)
            and address not in emails
            and not address.endswith((".png", ".jpg", ".webp"))
        ):
            emails.append(address)
    return Page(url, reader.title.strip()[:200], reader.site_name[:200], text, emails, reader.links)


async def _resolve(host: str) -> list[str]:
    infos = await asyncio.get_running_loop().getaddrinfo(host, None, type=socket.SOCK_STREAM)
    return [str(i[4][0]) for i in infos]


class Web:
    def __init__(
        self,
        tavily_key: str = "",
        *,
        enabled: bool = True,
        transport: httpx.AsyncBaseTransport | None = None,
        resolve: Callable[[str], Awaitable[list[str]]] = _resolve,
    ) -> None:
        self.tavily_key = tavily_key
        self.enabled = enabled
        self.transport = transport
        self.resolve = resolve
        self._robots: dict[str, RobotFileParser] = {}

    @property
    def can_search(self) -> bool:
        return self.enabled and bool(self.tavily_key)

    async def search(self, query: str, limit: int = 8) -> list[SearchResult]:
        if not self.can_search:
            raise WebError("Web search is not set up: add TAVILY_API_KEY on the server.")
        async with httpx.AsyncClient(timeout=30.0, transport=self.transport) as client:
            try:
                response = await client.post(
                    "https://api.tavily.com/search",
                    json={"query": query, "max_results": limit},
                    headers={"Authorization": f"Bearer {self.tavily_key}"},
                )
            except httpx.HTTPError as exc:
                raise WebError(f"Search failed: {type(exc).__name__}") from exc
        if response.status_code != 200:
            raise WebError(f"Search refused the request (status {response.status_code}).")
        return [
            SearchResult(r.get("title", ""), r.get("url", ""), r.get("content", ""))
            for r in response.json().get("results", [])
            if r.get("url")
        ]

    async def _public_ip(self, host: str) -> str:
        try:
            addresses = await self.resolve(host)
        except OSError as exc:
            raise WebError("That website's name does not resolve.") from exc
        if not addresses or not all(ipaddress.ip_address(a.split("%")[0]).is_global for a in addresses):
            raise WebError("That address is not a public website.")
        return addresses[0]

    async def _get(self, client: httpx.AsyncClient, url: str) -> tuple[str, int, str, str]:
        """One request to a checked address. Returns (url, status, content type or redirect, body)."""
        parts = urlsplit(url)
        host = parts.hostname or ""
        if parts.scheme not in ("http", "https") or not host or parts.port not in (None, 80, 443):
            raise WebError("Only ordinary http and https addresses can be read.")
        if is_blocked(host):
            raise WebError(f"{host} does not allow automated reading.")
        ip = await self._public_ip(host)
        # connect to the address that was checked, so a second DNS answer cannot redirect us inside
        target = httpx.URL(url).copy_with(host=ip)
        request = client.build_request(
            "GET", target, headers={"Host": host, "User-Agent": AGENT}, extensions={"sni_hostname": host}
        )
        response = await client.send(request, stream=True)
        try:
            if response.is_redirect:
                return url, response.status_code, response.headers.get("location", ""), ""
            body = bytearray()
            async for chunk in response.aiter_bytes():
                body += chunk
                if len(body) > _MAX_BYTES:
                    break
            encoding = response.encoding or "utf-8"
            kind = response.headers.get("content-type", "")
            return (
                url,
                response.status_code,
                kind,
                bytes(body[:_MAX_BYTES]).decode(encoding, errors="replace"),
            )
        finally:
            await response.aclose()

    async def _follow(self, client: httpx.AsyncClient, url: str) -> tuple[str, int, str, str]:
        for _hop in range(5):
            url, status, kind, body = await self._get(client, url)
            if status not in (301, 302, 303, 307, 308):
                return url, status, kind, body
            url = urljoin(url, kind)
        raise WebError("Too many redirects.")

    async def _allowed(self, client: httpx.AsyncClient, url: str) -> bool:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        robots = self._robots.get(origin)
        if robots is None:
            robots = RobotFileParser()
            _, status, _, body = await self._follow(client, origin + "/robots.txt")
            robots.parse(body.splitlines() if status == 200 else [])
            self._robots[origin] = robots
        return robots.can_fetch(AGENT, url)

    async def fetch(self, url: str) -> Page:
        if not self.enabled:
            raise WebError("Web reading is switched off on this server.")
        async with httpx.AsyncClient(timeout=15.0, transport=self.transport) as client:
            try:
                if not await self._allowed(client, url):
                    raise WebError("The site's robots.txt asks us not to read this page.")
                final, status, kind, body = await self._follow(client, url)
            except httpx.HTTPError as exc:
                raise WebError(f"Could not read the page: {type(exc).__name__}") from exc
        if status != 200:
            raise WebError(f"The page answered with status {status}.")
        if not kind.startswith(("text/html", "text/plain", "application/xhtml")):
            raise WebError("That address is not a web page.")
        return parse_page(final, body)
