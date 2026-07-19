def normalize_rss_items(items, source):
    normalized_items = []

    for item in items:
        normalized_items.append(
            {
                "source_id": source["id"],
                "source_name": source["name"],
                "title": item["title"],
                "link": item["link"],
                "description": item.get("description", ""),
                "content": item.get("content", ""),
                "published_at": item.get("published_at", ""),
                "guid": item.get("guid", ""),
            }
        )

    return normalized_items
