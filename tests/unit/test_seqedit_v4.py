"""E2-seq v4: chains, oracle reconciliation, references and the TYPED arm (no model calls)."""
import json

import pytest

from mdahe.evolution.edits import graph_diff
from mdahe.experiments import seqedit as S
from mdahe.runtime.contracts import CONTRACTS
from mdahe.verify.verifier import Verifier


@pytest.mark.parametrize("cid", ["A", "B", "C"])
def test_oracle_chain_valid_and_witnessed(cid):
    chain = S.CHAINS[cid]
    oracle = S.oracle_chain(chain)
    for i, (_, con) in enumerate(chain):
        m = oracle[i + 1]
        assert Verifier(CONTRACTS[con]).verify(m).verdict == "PASS", (cid, i)
        assert S.all_true(S.witness(m, i, chain)), (cid, i, S.witness(m, i, chain))


def test_chains_are_permutations_with_monotone_shifts():
    order = {"S0": 0, "S1": 1, "S5": 2}
    for chain in S.CHAINS.values():
        assert sorted(i for i, _ in chain) == sorted(i for i, _ in S.CHAINS["A"])
        cons = [order[c] for _, c in chain]
        assert cons == sorted(cons)


def test_references_compile_and_avoid_intent_names():
    for kind in ("dsl", "py", "typed"):
        ref = S.reference(kind)
        assert ref
        for name in ("PassedTests", "RegressionCheck", "Recover", "PatchCtx"):
            assert name not in ref, (kind, name)


def test_seed_order_differs_between_seeds():
    views = ["Behaviour", "Information", "Capability", "Operations"]
    orders = {tuple(S._order(s, views)) for s in range(5)}
    assert len(orders) > 1


class _Fake:
    """Answers TYPED prompts with the oracle's typed operations for the current step."""

    def __init__(self, ops_by_step):
        self.ops, self.i = ops_by_step, 0

    def complete(self, messages, **kw):
        class C:
            input_tokens = output_tokens = 1
        c = C()
        c.text = json.dumps(self.ops[self.i])
        self.i += 1
        return c


def test_typed_arm_deploys_oracle_ops(tmp_path):
    chain = S.CHAINS["B"]
    oracle = S.oracle_chain(chain)
    ops = [graph_diff(oracle[i], oracle[i + 1]) for i in range(len(chain))]
    res = S.run_seqedit(tmp_path, _Fake(ops), seeds=(0,), arms=("TYPED",), chains=("B",))
    rows = [json.loads(line) for line in open(tmp_path / "rows.jsonl")]
    assert all(r["deployed"] and r["chain_ok"] and r["harness_valid"] for r in rows), rows[-1]
    assert res["summary"]["TYPED"]["final_chain_ok"] == 1
