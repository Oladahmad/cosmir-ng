from collection.caption_collector import access_status_for_http_status, caption_source_type, list_authorised_caption_tracks


class _Request:
    def execute(self) -> dict:
        return {"items": [{"id": "caption-1", "snippet": {"videoId": "video-1", "language": "yo", "trackKind": "ASR", "isDraft": False}}]}


class _Captions:
    def list(self, **_kwargs: object) -> _Request:
        return _Request()


class _Client:
    def captions(self) -> _Captions:
        return _Captions()


def test_caption_track_provenance_uses_documented_asr_marker() -> None:
    tracks = list_authorised_caption_tracks(_Client(), "video-1")
    assert tracks[0].source_type == "automatically_generated_caption"
    assert caption_source_type(None) == "creator_provided_caption"


def test_access_failures_are_recorded_not_bypassed() -> None:
    assert access_status_for_http_status(403) == "access_restricted"
    assert access_status_for_http_status(404) == "caption_unavailable"
    assert access_status_for_http_status(500) == "collection_error"
