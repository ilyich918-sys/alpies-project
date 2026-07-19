def dedup_items(items):
    seen_links = set()
    deduped_items = []

    for item in items:
        link = item["link"]
        if link not in seen_links:
            seen_links.add(link)
            deduped_items.append(item)

    return deduped_items
