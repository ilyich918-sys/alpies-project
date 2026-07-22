"""Юнит-тесты разбора RSS/Atom (офлайн, без сети)."""
from __future__ import annotations

from src.infrastructure.fetch.rss import parse_feed
from src.infrastructure.fetch.sources import Source

_SRC = Source(id="cbr", name="Банк России", rss_url="https://example/rss")

RSS_2 = """<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel>
  <title>Feed</title>
  <item>
    <title>Ставка повышена до 18%</title>
    <link>https://example/a</link>
    <guid isPermaLink="false">ID_1</guid>
    <pubDate>Sun, 19 Jul 2026 12:22:26 +0300</pubDate>
  </item>
  <item>
    <title>Второй заголовок</title>
    <link>https://example/b</link>
    <guid>ID_2</guid>
  </item>
</channel></rss>""".encode("utf-8")

ATOM = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Feed</title>
  <entry>
    <title>Атом-новость</title>
    <link href="https://example/x"/>
    <id>tag:1</id>
  </entry>
</feed>""".encode("utf-8")


def test_parse_rss2_maps_fields():
    items = parse_feed(RSS_2, _SRC)
    assert len(items) == 2
    first = items[0]
    assert first.title == "Ставка повышена до 18%"
    assert first.url == "https://example/a"
    assert first.source_id == "cbr" and first.source_name == "Банк России"
    assert first.id == "cbr:ID_1"  # id источника + guid


def test_parse_atom_link_from_href():
    items = parse_feed(ATOM, _SRC)
    assert len(items) == 1
    assert items[0].title == "Атом-новость"
    assert items[0].url == "https://example/x"  # href, не текст


def test_limit_caps_number_of_items():
    assert len(parse_feed(RSS_2, _SRC, limit=1)) == 1


def test_items_without_title_skipped():
    xml = """<rss version="2.0"><channel>
      <item><link>https://x/1</link></item>
      <item><title>Есть заголовок</title></item>
    </channel></rss>""".encode("utf-8")
    items = parse_feed(xml, _SRC)
    assert len(items) == 1 and items[0].title == "Есть заголовок"
