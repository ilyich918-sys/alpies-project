def get_rss_sources(sources):
    rss_sources = []

    for group_sources in sources.values():
        if not isinstance(group_sources, list):
            continue

        for source in group_sources:
            if source.get("rss_url"):
                rss_sources.append(
                    {
                        "id": source["id"],
                        "name": source["name"],
                        "rss_url": source["rss_url"],
                    }
                )

    return rss_sources
