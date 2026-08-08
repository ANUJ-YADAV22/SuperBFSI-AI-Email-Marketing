from tracker.email_tracker import EmailTracker


def _sent_kwargs(email="a@example.com"):
    return dict(
        email=email,
        customer_name="A",
        product="Credit Card",
        tone="Friendly",
        send_time="Morning",
        conversion_score=0.7,
    )


def test_record_sent_creates_entry(tmp_json_store):
    tracker = EmailTracker(path=tmp_json_store)
    token = tracker.record_sent(**_sent_kwargs())
    assert token
    record = tracker._find("a@example.com")
    assert record is not None
    assert record["product"] == "Credit Card"
    assert record["opened"] is False
    assert record["clicked"] is False


def test_record_sent_overwrites_on_resend(tmp_json_store):
    tracker = EmailTracker(path=tmp_json_store)
    tracker.record_sent(**_sent_kwargs())
    tracker.record_sent(**_sent_kwargs())
    matches = [r for r in tracker._data if r["email"] == "a@example.com"]
    assert len(matches) == 1


def test_record_opened_sets_flag(tmp_json_store):
    tracker = EmailTracker(path=tmp_json_store)
    tracker.record_sent(**_sent_kwargs())
    tracker.record_opened("a@example.com")
    record = tracker._find("a@example.com")
    assert record["opened"] is True
    assert record["status"] == "opened"


def test_record_clicked_implies_opened(tmp_json_store):
    tracker = EmailTracker(path=tmp_json_store)
    tracker.record_sent(**_sent_kwargs())
    tracker.record_clicked("a@example.com")
    record = tracker._find("a@example.com")
    assert record["clicked"] is True
    assert record["opened"] is True


def test_record_converted_implies_clicked(tmp_json_store):
    tracker = EmailTracker(path=tmp_json_store)
    tracker.record_sent(**_sent_kwargs())
    tracker.record_converted("a@example.com")
    record = tracker._find("a@example.com")
    assert record["converted"] is True
    assert record["clicked"] is True


def test_unknown_email_events_are_noops(tmp_json_store):
    tracker = EmailTracker(path=tmp_json_store)
    # Should not raise even though the email was never recorded as sent
    tracker.record_opened("ghost@example.com")
    tracker.record_clicked("ghost@example.com")
    assert tracker._find("ghost@example.com") is None


def test_persists_across_instances(tmp_json_store):
    tracker1 = EmailTracker(path=tmp_json_store)
    tracker1.record_sent(**_sent_kwargs())

    tracker2 = EmailTracker(path=tmp_json_store)
    assert tracker2._find("a@example.com") is not None
