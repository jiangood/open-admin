from __future__ import annotations

from types import SimpleNamespace

from open_admin.core import files


def test_s3_client_is_cached_by_config_signature(monkeypatch):
    calls = []

    def fake_create(endpoint, region, access_key, secret_key, path_style):
        calls.append((endpoint, region, access_key, secret_key, path_style))
        return object()

    files._cached_s3_client.cache_clear()
    monkeypatch.setattr(files, "_create_s3_client", fake_create)
    try:
        settings = SimpleNamespace(
            s3_endpoint="http://s3.local",
            s3_region="us-east-1",
            s3_access_key="ak",
            s3_secret_key="sk",
            s3_path_style=True,
        )
        first = files._s3_client(settings)
        second = files._s3_client(settings)
        assert first is second
        assert len(calls) == 1
        assert calls[0] == ("http://s3.local", "us-east-1", "ak", "sk", True)

        changed = SimpleNamespace(**{**vars(settings), "s3_path_style": False})
        third = files._s3_client(changed)
        assert third is not first
        assert len(calls) == 2
        assert calls[1] == ("http://s3.local", "us-east-1", "ak", "sk", False)
    finally:
        files._cached_s3_client.cache_clear()
