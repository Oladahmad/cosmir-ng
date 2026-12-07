import logging

from collection.collection_manager import discover_candidates


class _Request:
    def __init__(self, response: dict) -> None:
        self.response = response

    def execute(self) -> dict:
        return self.response


class _SearchResource:
    def __init__(self, responses: list[dict]) -> None:
        self.responses = iter(responses)

    def list(self, **_kwargs: object) -> _Request:
        return _Request(next(self.responses))


class _VideosResource:
    def list(self, **kwargs: object) -> _Request:
        ids = str(kwargs["id"]).split(",")
        return _Request({"items": [{"id": video_id, "contentDetails": {"caption": "true"}} for video_id in ids]})


class _YouTube:
    def __init__(self) -> None:
        self._search = _SearchResource([
            {"items": [{"id": {"videoId": "yoruba-1"}, "snippet": {"title": "Yoruba"}}]},
            {"items": [{"id": {"videoId": "igbo-1"}, "snippet": {"title": "Igbo"}}]},
        ])

    def search(self) -> _SearchResource:
        return self._search

    def videos(self) -> _VideosResource:
        return _VideosResource()


def test_discovery_rotates_across_groups_and_retains_provenance() -> None:
    run = discover_candidates(
        youtube=_YouTube(),
        queries={"Yoruba": ("yoruba song",), "Igbo": ("igbo song",)},
        target=2,
        region_code="NG",
        max_pages=1,
        page_size=50,
        captions_only=False,
        logger=logging.getLogger("test.collection"),
    )

    assert [record["video_id"] for record in run.records] == ["yoruba-1", "igbo-1"]
    assert run.records[0]["discovery_provenance"] == [{"language_group": "Yoruba", "query": "yoruba song"}]


def test_discovery_reserves_target_capacity_across_groups() -> None:
    run = discover_candidates(
        youtube=_YouTube(),
        queries={"Yoruba": ("yoruba song",), "Igbo": ("igbo song",)},
        target=2,
        region_code="NG",
        max_pages=1,
        page_size=50,
        captions_only=True,
        logger=logging.getLogger("test.collection"),
    )

    assert [record["discovery_language_group"] for record in run.records] == ["Yoruba", "Igbo"]
