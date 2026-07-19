import time
import xml.etree.ElementTree as ET
from urllib.parse import urljoin
from urllib.request import Request, urlopen


def _local_name(tag):
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _find_text_any(item, candidate_names):
    candidate_names = set(candidate_names)

    for child in list(item):
        if _local_name(child.tag) in candidate_names:
            return child.text or ""

    return ""


def fetch_rss(rss_url):
    content = None

    for attempt in range(3):
        request = Request(
            rss_url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/122.0.0.0 Safari/537.36"
                )
            },
        )

        try:
            with urlopen(request, timeout=15) as response:
                content = response.read()
            break
        except Exception:
            if attempt == 2:
                raise
            time.sleep(1)

    root = ET.fromstring(content)
    items = []

    for item in root.findall(".//item"):
        title = item.findtext("title") or _find_text_any(item, {"title"})
        link = item.findtext("link") or _find_text_any(item, {"link"})
        link = urljoin(rss_url, link or "")
        description = item.findtext("description") or _find_text_any(
            item, {"description", "summary"}
        )
        content_encoded = _find_text_any(item, {"encoded", "content"})
        pub_date = item.findtext("pubDate") or _find_text_any(
            item, {"pubDate", "published", "updated"}
        )
        guid = item.findtext("guid") or _find_text_any(item, {"guid", "id"})

        items.append(
            {
                "title": title,
                "link": link,
                "description": description,
                "content": content_encoded,
                "published_at": pub_date,
                "guid": guid,
            }
        )

    return items
