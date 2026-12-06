import pytest

from llm_localizator.web.server import _LoopbackServer


@pytest.mark.parametrize("exc, silent", [(ConnectionResetError(), True), (ValueError("boom"), False)])
def test_handle_error_hides_only_client_disconnects(capsys, exc, silent):
    server = _LoopbackServer.__new__(_LoopbackServer)  # no socket needed
    try:
        raise exc
    except type(exc):
        server.handle_error(None, ("127.0.0.1", 1))
    assert (capsys.readouterr().err == "") is silent
