from feedback.feedback_store import FeedbackStore, SIGNAL_WEIGHTS


def test_record_appends_event_with_correct_weight(tmp_json_store):
    store = FeedbackStore(path=tmp_json_store)
    event = store.record(email="a@example.com", customer_name="A", signal="clicked")
    assert event["signal_weight"] == SIGNAL_WEIGHTS["clicked"]
    assert event["used_in_training"] is False


def test_get_stats_counts_by_signal(tmp_json_store):
    store = FeedbackStore(path=tmp_json_store)
    store.record(email="a@example.com", customer_name="A", signal="clicked")
    store.record(email="b@example.com", customer_name="B", signal="unsubscribe")
    stats = store.get_stats()
    assert stats["total"] == 2
    assert stats["positive"] == 1
    assert stats["negative"] == 1
    assert stats["by_signal"] == {"clicked": 1, "unsubscribe": 1}


def test_get_stats_empty_store(tmp_json_store):
    store = FeedbackStore(path=tmp_json_store)
    assert store.get_stats() == {"total": 0, "by_signal": {}, "unused": 0, "records": []}


def test_mark_used_excludes_from_get_unused(tmp_json_store):
    store = FeedbackStore(path=tmp_json_store)
    event = store.record(email="a@example.com", customer_name="A", signal="opened")
    assert len(store.get_unused()) == 1
    store.mark_used([event["id"]])
    assert len(store.get_unused()) == 0


def test_sync_from_tracker_derives_signals(tmp_json_store):
    store = FeedbackStore(path=tmp_json_store)
    tracker_records = [
        {"email": "a@example.com", "customer_name": "A", "converted": True, "status": "converted"},
        {"email": "b@example.com", "customer_name": "B", "clicked": True, "status": "clicked"},
        {"email": "c@example.com", "customer_name": "C", "opened": True, "status": "opened"},
        {"email": "d@example.com", "customer_name": "D", "status": "sent"},  # ignored
    ]
    new_count = store.sync_from_tracker(tracker_records)
    assert new_count == 4
    signals = {e["email"]: e["signal"] for e in store.get_stats()["records"]}
    assert signals == {
        "a@example.com": "converted",
        "b@example.com": "clicked",
        "c@example.com": "opened",
        "d@example.com": "ignored",
    }


def test_sync_from_tracker_does_not_duplicate(tmp_json_store):
    store = FeedbackStore(path=tmp_json_store)
    records = [{"email": "a@example.com", "customer_name": "A", "opened": True, "status": "opened"}]
    store.sync_from_tracker(records)
    second_pass = store.sync_from_tracker(records)
    assert second_pass == 0
