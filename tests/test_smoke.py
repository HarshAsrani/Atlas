from atlas.smoke import evaluate


def test_pass():
    assert evaluate(200, 0.8, "yes", 2.0).ok


def test_slow_fails():
    r = evaluate(200, 2.5, "yes", 2.0)
    assert not r.ok and "2.50s" in r.reason


def test_http_error_fails():
    assert not evaluate(503, 0.1, "", 2.0).ok


def test_empty_completion_fails():
    assert not evaluate(200, 0.1, "  ", 2.0).ok


def test_query_parses_completion(monkeypatch):
    import httpx

    from atlas.smoke import query

    def fake_post(url, json, timeout, **kw):
        assert url == "http://x/v1/chat/completions"
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "yes"}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    status, elapsed, text = query("http://x/", "m", "p")
    assert (status, text) == (200, "yes") and elapsed >= 0


def test_query_non_200(monkeypatch):
    import httpx

    from atlas.smoke import query

    monkeypatch.setattr(
        httpx,
        "post",
        lambda url, json, timeout, **kw: httpx.Response(503, request=httpx.Request("POST", url)),
    )
    assert query("http://x", "m", "p")[::2] == (503, "")


def test_check_url_flags_dashboard():
    from atlas.smoke import check_url

    assert check_url("https://modal.com/apps/me/main/deployed/atlas-vllm")
    assert check_url("https://me--atlas-vllm-serve.modal.run") is None
