import json
import urllib.request

import pytest

from anyface import App


def make_app() -> App:
    app = App(title="Tools")

    @app
    def shout(text: str, times: int = 1) -> str:
        return " ".join([text.upper()] * times)

    return app


def get(url: str) -> str:
    with urllib.request.urlopen(url, timeout=5) as response:
        return response.read().decode()


def post_json(url: str, payload: dict) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.loads(response.read())


def port_of(url: str) -> int:
    return int(url.rsplit(":", 1)[1])


def test_serve_web_returns_at_once_and_stop_frees_the_port(capsys):
    app = make_app()
    server = app.serve(web=True, port=0)
    try:
        assert server.url in capsys.readouterr().out
        assert "Shout" in get(server.url + "/")
        assert json.loads(get(server.url + "/health")) == {"status": "ok"}
        with pytest.raises(RuntimeError, match="can't use port"):
            app.serve(web=True, port=port_of(server.url))
    finally:
        server.stop()
    server.stop()

    with app.serve(web=True, port=port_of(server.url)) as again:
        assert again.url == server.url
        assert "Shout" in get(again.url + "/")


def test_serve_api_and_web_and_api_together():
    app = make_app()
    with app.serve(api=True, port=0) as server:
        assert json.loads(get(server.url + "/health")) == {"status": "ok"}
        assert post_json(server.url + "/shout", {"text": "hey", "times": 2}) == {"result": "HEY HEY"}
        with pytest.raises(RuntimeError, match="can't use port"):
            app.serve(api=True, port=port_of(server.url))
    port = port_of(server.url)

    with app.serve(web=True, api=True, port=port) as both:
        assert both.url == server.url
        assert "Shout" in get(both.url + "/")
        assert json.loads(get(both.url + "/api/health")) == {"status": "ok"}
        assert post_json(both.url + "/api/shout", {"text": "hey"}) == {"result": "HEY"}


def test_serve_needs_web_or_api():
    with pytest.raises(ValueError, match="web=True, api=True, or both"):
        make_app().serve(port=0)


def test_serve_keeps_the_token_and_public_warning(monkeypatch, capsys):
    monkeypatch.setenv("ANYFACE_TOKEN", "a-long-enough-token")
    app = make_app()
    with app.serve(web=True, host="0.0.0.0", port=0, token_env=True) as server:
        assert "Log in" in get(server.url + "/")
        assert json.loads(get(server.url + "/health")) == {"status": "ok"}
    assert "asks for the token" in capsys.readouterr().err

    with app.serve(web=True, host="0.0.0.0", port=0) as server:
        assert "Shout" in get(server.url + "/")
    assert "warning" in capsys.readouterr().err
