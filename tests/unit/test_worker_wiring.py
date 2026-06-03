def test_worker_module_exposes_broker_and_loops():
    import worker.__main__ as w

    assert hasattr(w, "broker")
    assert hasattr(w, "relay_loop")
    assert hasattr(w, "reconciler_loop")
    assert hasattr(w, "metrics_loop")
    assert hasattr(w, "deliver")
