from hypothesis import given, settings, strategies as st

from mdahe.runtime.state import Exhausted, Ledger, MemoryState


@settings(max_examples=300, deadline=None)
@given(model=st.integers(0, 20), host=st.integers(0, 20), reserved=st.integers(0, 5),
       debits=st.lists(st.tuples(st.sampled_from(["llm_calls", "test_runs"]), st.integers(0, 3), st.booleans()),
                       max_size=40))
def test_resources_monotone_and_ceilings(model, host, reserved, debits):
    led = Ledger({"llm_calls": model, "test_runs": model}, {"llm_calls": host, "test_runs": host}, reserved_tests=reserved)
    prev = dict(led.used)
    for k, n, val in debits:
        try:
            led.charge(k, n, validation=val)
        except Exhausted:
            pass
        assert all(led.used[x] >= prev[x] for x in prev)           # monotone debits
        assert led.used[k] <= min(model, host)                      # never beyond either ceiling
        prev = dict(led.used)


@settings(max_examples=200, deadline=None)
@given(epochs=st.lists(st.tuples(st.sets(st.sampled_from("abcdefgh")), st.sets(st.sampled_from("abcdefgh"))),
                       min_size=1, max_size=8))
def test_memory_newly_lost_is_subset_of_ever_passed(epochs):
    mem = MemoryState()
    ever = set()
    for i, (p, f) in enumerate(epochs):
        f = f - p
        mem.write_report("S", 1, "test_id", {"passed": sorted(p), "failing": sorted(f)}, i, 1000)
        ever |= p
        lost = set(mem.read("S", "newly_lost", 1, sorted(f)))
        assert lost <= ever and lost <= f
    assert mem.read("S", "ids", 2, []) == [] and mem.stale_reads == 1   # incompatible version never read
