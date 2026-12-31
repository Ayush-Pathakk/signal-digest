"""Small homepage index; full history is fetched only on explicit archive navigation."""
from src.health import atomic_json


def write_index(path, digest, memory, radar):
    current = {s.id for s in digest.stories}
    links = {}
    for story in memory["stories"]:
        for sid in current.intersection(story["story_ids"]):
            links[sid] = {"memory_id": story["memory_id"], "related_count": len(story["related"])}
    result = {"schema_version": 1, "edition": digest.edition, "story_count":len(memory["stories"]),
              "company_count":len(radar["companies"]), "current_stories":links}
    atomic_json(path,result)
    return result
