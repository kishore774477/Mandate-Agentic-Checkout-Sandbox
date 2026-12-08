from mandate.audit import AuditLog, GENESIS_HASH


def make_log_with_entries(n=3):
    log = AuditLog()
    for i in range(n):
        log.append(
            mandate_id="t1", merchant_id="m_green_mart", amount=100.0 * (i + 1), category="groceries",
            decision="approved", fraud_score=5, checks=[{"name": "x", "passed": True, "detail": "ok"}],
        )
    return log


def test_genesis_entry_links_to_genesis_hash():
    log = make_log_with_entries(1)
    assert log.entries[0].prev_hash == GENESIS_HASH


def test_chain_links_each_entry_to_the_previous_hash():
    log = make_log_with_entries(4)
    for i in range(1, 4):
        assert log.entries[i].prev_hash == log.entries[i - 1].entry_hash


def test_fresh_chain_verifies_as_valid():
    log = make_log_with_entries(5)
    status = log.verify_chain()
    assert status["valid"] is True
    assert status["broken_at"] is None
    assert status["n_entries"] == 5


def test_tampering_breaks_the_chain_from_that_point_forward():
    log = make_log_with_entries(5)
    log.tamper(2, new_amount=999999.0)
    status = log.verify_chain()
    assert status["valid"] is False
    assert status["broken_at"] == 2


def test_tampering_the_last_entry_only_breaks_that_one():
    log = make_log_with_entries(5)
    log.tamper(4, new_amount=1.0)
    status = log.verify_chain()
    assert status["valid"] is False
    assert status["broken_at"] == 4
    assert len(status["problems"]) == 1


def test_untampered_entries_are_not_flagged():
    log = make_log_with_entries(5)
    log.tamper(2, new_amount=999999.0)
    status = log.verify_chain()
    flagged_ids = {p["entry_id"] for p in status["problems"]}
    assert 0 not in flagged_ids and 1 not in flagged_ids
