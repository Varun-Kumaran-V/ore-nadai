"""Stage 1 of Loop 2: Official portal and PDF circular fetcher (RQ-13)."""

import hashlib
import re
import zlib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

import httpx


@dataclass(slots=True)
class SourceSection:
    """Extracted clean text section anchored to a source URL fragment or page."""

    anchor_id: str
    heading: str
    text: str


@dataclass(slots=True)
class IngestedDocument:
    """Normalized official scheme text with anchor sections and drift hash."""

    source_url: str
    title: str
    raw_text: str
    content_hash: str
    sections: list[SourceSection] = field(default_factory=list)
    fetched_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    is_official_domain: bool = True


class _HTMLTextExtractor(HTMLParser):
    """Lightweight stdlib HTML-to-section extractor skipping scripts and styles."""

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._in_title = False
        self._in_heading = False
        self.title = ""
        self.chunks: list[tuple[str, str]] = []
        self._current_heading = "Overview"
        self._buffer: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        _ = attrs
        tag_low = tag.lower()
        if tag_low in ("script", "style", "noscript"):
            self._skip_depth += 1
        elif tag_low == "title":
            self._in_title = True
        elif tag_low in ("h1", "h2", "h3", "h4"):
            self._flush_section()
            self._in_heading = True
            self._buffer = []

    def handle_endtag(self, tag: str) -> None:
        tag_low = tag.lower()
        if tag_low in ("script", "style", "noscript") and self._skip_depth > 0:
            self._skip_depth -= 1
        elif tag_low == "title":
            self._in_title = False
        elif tag_low in ("h1", "h2", "h3", "h4") and self._in_heading:
            self._current_heading = " ".join(self._buffer).strip() or "Section"
            self._in_heading = False
            self._buffer = []

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        cleaned = re.sub(r"\s+", " ", data).strip()
        if not cleaned:
            return
        if self._in_title:
            self.title = f"{self.title} {cleaned}".strip()
        self._buffer.append(cleaned)

    def _flush_section(self) -> None:
        body = " ".join(self._buffer).strip()
        if body:
            self.chunks.append((self._current_heading, body))
        self._buffer = []

    def finalize(self) -> list[SourceSection]:
        self._flush_section()
        sections: list[SourceSection] = []
        for idx, (heading, text) in enumerate(self.chunks, start=1):
            slug = re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")[:32] or f"sec-{idx}"
            sections.append(SourceSection(anchor_id=f"{slug}-{idx}", heading=heading, text=text))
        return sections


def _extract_pdf_text(pdf_bytes: bytes) -> list[SourceSection]:
    """Best-effort PDF text extraction from uncompressed or FlateDecode streams."""
    texts: list[str] = []
    for match in re.finditer(rb"stream[\r\n]+(.*?)[\r\n]+endstream", pdf_bytes, re.DOTALL):
        stream = match.group(1)
        try:
            decoded_bytes = zlib.decompress(stream)
        except zlib.error:
            decoded_bytes = stream
        decoded = decoded_bytes.decode("latin-1", errors="ignore")
        literals = re.findall(r"\(([^()]*)\)\s*Tj", decoded)
        if literals:
            texts.append(" ".join(literals))

    if not texts:
        fallback = re.findall(r"[A-Za-z0-9 ,.;:/()\-\n]{12,}", pdf_bytes.decode("latin-1", errors="ignore"))
        texts = [" ".join(fallback)]

    joined = re.sub(r"\s+", " ", " ".join(texts)).strip()
    return [SourceSection(anchor_id="page-1", heading="PDF Document", text=joined)] if joined else []


def _split_plain_text_sections(raw_text: str) -> list[SourceSection]:
    """Split structured plain text / Markdown into anchored sections."""
    lines = [line.rstrip() for line in raw_text.splitlines()]
    sections: list[SourceSection] = []
    heading = "Overview"
    buf: list[str] = []
    idx = 0

    for line in lines:
        heading_match = re.match(r"^(?:#{1,4}\s+|\[([A-Za-z0-9_-]+)\]\s*)(.+)$", line.strip())
        if heading_match:
            body = " ".join(x.strip() for x in buf if x.strip())
            if body:
                idx += 1
                slug = re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")[:32] or f"sec-{idx}"
                sections.append(SourceSection(anchor_id=f"{slug}-{idx}", heading=heading, text=body))
            heading = heading_match.group(2).strip()
            buf = []
        else:
            buf.append(line)

    tail = " ".join(x.strip() for x in buf if x.strip())
    if tail:
        idx += 1
        slug = re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")[:32] or f"sec-{idx}"
        sections.append(SourceSection(anchor_id=f"{slug}-{idx}", heading=heading, text=tail))
    return sections


class IngestAgent:
    """Fetches official `.gov.in`/`.nic.in` portals or local circulars and computes drift hashes."""

    OFFICIAL_SUFFIXES = (".gov.in", ".nic.in", ".org.in")

    @classmethod
    def is_official_url(cls, source_url: str) -> bool:
        """Return True if URL hostname belongs to an Indian official government domain."""
        parsed = urlparse(source_url)
        host = (parsed.hostname or "").lower()
        return any(host.endswith(suffix) for suffix in cls.OFFICIAL_SUFFIXES)

    @staticmethod
    def compute_hash(text: str) -> str:
        """Compute canonical SHA-256 content hash for source drift detection."""
        normalized = re.sub(r"\s+", " ", text).strip()
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    def ingest_text(
        self,
        *,
        source_url: str,
        title: str,
        raw_text: str,
    ) -> IngestedDocument:
        """Normalize already-fetched or admin-supplied official circular text."""
        cleaned = re.sub(r"[ \t]+", " ", raw_text).strip()
        sections = _split_plain_text_sections(cleaned)
        if not sections and cleaned:
            sections = [SourceSection(anchor_id="sec-1", heading=title, text=cleaned)]
        return IngestedDocument(
            source_url=source_url,
            title=title,
            raw_text=cleaned,
            content_hash=self.compute_hash(cleaned),
            sections=sections,
            is_official_domain=self.is_official_url(source_url),
        )

    async def fetch_source(
        self,
        source_url: str,
        *,
        title: str | None = None,
        raw_text_override: str | None = None,
    ) -> IngestedDocument:
        """Fetch official portal/PDF or local circular path and normalize into sections."""
        if raw_text_override is not None:
            return self.ingest_text(
                source_url=source_url,
                title=title or "Official Scheme Circular",
                raw_text=raw_text_override,
            )

        local_path = Path(source_url)
        if local_path.exists() and local_path.is_file():
            raw_bytes = local_path.read_bytes()
            if local_path.suffix.lower() == ".pdf":
                sections = _extract_pdf_text(raw_bytes)
                combined = "\n".join(f"## {s.heading}\n{s.text}" for s in sections)
            elif local_path.suffix.lower() in (".html", ".htm"):
                parser = _HTMLTextExtractor()
                parser.feed(raw_bytes.decode("utf-8", errors="ignore"))
                sections = parser.finalize()
                title = title or parser.title or local_path.stem
                combined = "\n".join(f"## {s.heading}\n{s.text}" for s in sections)
            else:
                text = raw_bytes.decode("utf-8", errors="ignore")
                return self.ingest_text(
                    source_url=str(local_path),
                    title=title or local_path.stem,
                    raw_text=text,
                )
            return IngestedDocument(
                source_url=str(local_path),
                title=title or local_path.stem,
                raw_text=combined,
                content_hash=self.compute_hash(combined),
                sections=sections,
                is_official_domain=False,
            )

        async with httpx.AsyncClient(follow_redirects=True, timeout=15.0) as client:
            resp = await client.get(source_url)
            resp.raise_for_status()
            content_type = resp.headers.get("content-type", "").lower()
            if "pdf" in content_type or source_url.lower().endswith(".pdf"):
                sections = _extract_pdf_text(resp.content)
                doc_title = title or Path(urlparse(source_url).path).stem or "Official PDF"
            else:
                parser = _HTMLTextExtractor()
                parser.feed(resp.text)
                sections = parser.finalize()
                doc_title = title or parser.title or source_url

        combined = "\n".join(f"## {s.heading}\n{s.text}" for s in sections)
        return IngestedDocument(
            source_url=source_url,
            title=doc_title,
            raw_text=combined,
            content_hash=self.compute_hash(combined),
            sections=sections,
            is_official_domain=self.is_official_url(source_url),
        )
