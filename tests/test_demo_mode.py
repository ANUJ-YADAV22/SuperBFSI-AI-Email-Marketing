import importlib


def test_query_ollama_demo_mode_returns_canned_email(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    from utils import llm
    importlib.reload(llm)
    result = llm.query_ollama("anything")
    assert "{{name}}" in result
    assert "Subject:" in result
    # restore for other tests
    monkeypatch.delenv("DEMO_MODE", raising=False)
    importlib.reload(llm)


def test_send_email_demo_mode_skips_real_smtp(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    import email_sender
    importlib.reload(email_sender)
    status, token = email_sender.send_email("someone@example.com", "Subject", "Body")
    assert "DEMO MODE" in status
    assert token
    monkeypatch.delenv("DEMO_MODE", raising=False)
    importlib.reload(email_sender)
