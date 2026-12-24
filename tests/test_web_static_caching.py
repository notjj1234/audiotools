"""Caddy cache headers for the hosted SPA (repeat visits should not re-download)."""

from __future__ import annotations

from pathlib import Path

CADDYFILE = Path(__file__).resolve().parents[1] / "Caddyfile"


def _handle(prefix: str) -> str:
    text = CADDYFILE.read_text(encoding="utf-8")
    start = text.find(f"\thandle {prefix}{{")
    assert start != -1, prefix
    return text[start : text.find("\n\t}", start)]


def test_hashed_assets_are_cached_forever_and_never_fall_back_to_html():
    """A missing hashed file must 404: index.html cached as immutable under a bundle
    URL would break that URL until the browser cache is cleared (e.g. after a rollback)."""
    block = _handle("/assets/* ")
    assert 'header Cache-Control "public, max-age=31536000, immutable" {' in block
    # Only successful responses: an immutable 404 would stick after a rollback too.
    assert "match status 2xx" in block
    assert "file_server" in block
    assert "try_files" not in block


def test_fonts_are_cached_but_not_immutable():
    block = _handle("/fonts/* ")
    assert 'header Cache-Control "public, max-age=2592000" {' in block
    assert "match status 2xx" in block
    assert "try_files" not in block


def test_index_and_spa_routes_revalidate():
    """index.html names the hashed bundles, so it must revalidate or deploys go unseen."""
    block = _handle("")
    assert 'header Cache-Control "no-cache"' in block
    assert "try_files {path} /index.html" in block


def test_responses_are_compressed_with_zstd_first():
    assert "encode zstd gzip" in CADDYFILE.read_text(encoding="utf-8")


def test_body_and_heading_fonts_are_preloaded():
    """Without preload the text paints in a fallback face, then swaps (visible jump)."""
    web = CADDYFILE.parent / "web"
    index = (web / "index.html").read_text(encoding="utf-8")
    for name in ("Satoshi-Regular", "Satoshi-Medium", "Satoshi-Bold"):
        tag = (
            f'<link rel="preload" href="/fonts/satoshi/{name}.woff2" '
            'as="font" type="font/woff2" crossorigin />'
        )
        assert tag in index
        assert (web / "public" / "fonts" / "satoshi" / f"{name}.woff2").is_file()
    assert index.find('rel="preload"') < index.find("/fonts/satoshi.css")
