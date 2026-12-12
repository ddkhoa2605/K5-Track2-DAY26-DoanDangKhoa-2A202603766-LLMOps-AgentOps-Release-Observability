"""Test biên bổ sung của riêng tôi cho digest, gate, release và psi."""

import json

import pytest

from lab.bundle import compute_digest
from lab.drift import psi
from lab.gate import QUALITY_CHECKS, decide
from lab.release import AUDIT_FIELDS, decide_and_record

BASE = {"model": "logix-mini", "params": {"temperature": 0.2, "max_tokens": 256}, "prompt": "p",
        "tools": [{"name": "t", "parameters": {"a": "string", "b": "string"}}]}


# ---------- digest ----------
def test_digest_ignores_key_order_even_nested():
    other = {"tools": [{"parameters": {"b": "string", "a": "string"}, "name": "t"}], "prompt": "p",
             "params": {"max_tokens": 256, "temperature": 0.2}, "model": "logix-mini"}
    assert compute_digest(other) == compute_digest(BASE)


@pytest.mark.parametrize("field,value", [("model", "logix-pro"), ("prompt", "q"),
                                         ("params", {"temperature": 0.2, "max_tokens": 512}),
                                         ("tools", [])])
def test_digest_changes_for_every_pinned_field(field, value):
    assert compute_digest({**BASE, field: value}) != compute_digest(BASE)


def test_digest_ignores_commit_message_and_name():
    assert compute_digest({**BASE, "commit_message": "x", "name": "y"}) == compute_digest(BASE)


# ---------- gate ----------
def test_gate_equal_to_threshold_is_ok(policy, metrics):
    g = decide(metrics(), metrics(score=0.78, p95_latency_ms=1300.0, cost_per_item_usd=0.0002,
                                  json_valid_rate=0.95, tool_error_rate=0.05), policy)
    assert g["decision"] == "PASS", g["reasons"]


def test_gate_small_drop_above_any_absolute_bar_still_fails(policy, metrics):
    g = decide(metrics(score=0.90), metrics(score=0.87), policy)
    assert g["decision"] == "FAIL"
    assert [c["name"] for c in g["checks"] if not c["ok"]] == ["score_drop"]


def test_gate_computes_all_checks_when_several_fail(policy, metrics):
    g = decide(metrics(), metrics(score=0.5, tool_error_rate=0.5, json_valid_rate=0.5,
                                  p95_latency_ms=9000.0, cost_per_item_usd=0.01), policy)
    assert g["decision"] == "FAIL"
    assert [c["name"] for c in g["checks"]] == list(QUALITY_CHECKS)
    assert len(g["reasons"]) == 5


@pytest.mark.parametrize("bad", [{"n": 14}, {"judge_coverage": 0.5}, {"score": None}])
def test_gate_inconclusive_has_priority_over_fail(policy, metrics, bad):
    g = decide(metrics(), metrics(tool_error_rate=0.9, **bad), policy)
    assert g["decision"] == "INCONCLUSIVE" and g["reasons"]


def test_gate_inconclusive_when_key_missing(policy, metrics):
    cand = metrics()
    del cand["p95_latency_ms"]
    assert decide(metrics(), cand, policy)["decision"] == "INCONCLUSIVE"


def test_gate_inconclusive_when_baseline_is_weak(policy, metrics):
    assert decide(metrics(n=5), metrics(), policy)["decision"] == "INCONCLUSIVE"
    assert decide(metrics(p95_latency_ms=0), metrics(), policy)["decision"] == "INCONCLUSIVE"
    assert decide(metrics(cost_per_item_usd=0), metrics(), policy)["decision"] == "INCONCLUSIVE"


# ---------- release ----------
class Reg:
    def __init__(self):
        self.prod = 1
        self.versions = {1: {"version": 1, "digest": "sha256:aaaa"}}
        self.registered = 0

    def register(self, bundle):
        self.registered += 1
        self.versions[2] = {"version": 2, "digest": bundle.digest}
        return self.versions[2]

    def set_label(self, version, label="production", reason=""):
        self.prod = version

    def by_label(self, label="production"):
        return self.versions[self.prod]


class B:
    digest = "sha256:bbbb"
    data = {}
    path = None


def _rel(tmp_path, policy, decision, override=None):
    reg = Reg()
    rec = decide_and_record(release_id="rel-x", gate_result={"decision": decision}, candidate=B(),
                            baseline_entry=reg.by_label(), registry=reg, audit_path=tmp_path / "a.jsonl",
                            policy=policy, dataset_version="ds", evidence={"gate": "g.json"}, actor="me",
                            override=override)
    return reg, rec


OVERRIDE = {"name": "emergency-promotion-v1", "reason": "sales ép", "ticket": "INC-1"}


def test_release_inconclusive_pauses_without_promoting(tmp_path, policy):
    reg, rec = _rel(tmp_path, policy, "INCONCLUSIVE")
    assert rec["action"] == "paused" and reg.prod == 1 and rec["production_version_after"] == 1


def test_release_override_promotes_and_records_it(tmp_path, policy):
    reg, rec = _rel(tmp_path, policy, "FAIL", OVERRIDE)
    assert rec["action"] == "override-promoted" and reg.prod == 2 and rec["override"] == OVERRIDE
    line = json.loads((tmp_path / "a.jsonl").read_text(encoding="utf-8").strip())
    assert set(AUDIT_FIELDS) <= set(line) and line["release_id"] == "rel-x"


@pytest.mark.parametrize("bad", [{**OVERRIDE, "name": "nope"}, {**OVERRIDE, "reason": ""}, {**OVERRIDE, "ticket": "  "},
                                 {"name": "emergency-promotion-v1"}])
def test_release_invalid_override_has_no_side_effects(tmp_path, policy, bad):
    with pytest.raises(ValueError):
        _rel(tmp_path, policy, "INCONCLUSIVE", bad)
    assert not (tmp_path / "a.jsonl").exists()


def test_release_invalid_override_does_not_register(tmp_path, policy):
    reg = Reg()
    with pytest.raises(ValueError):
        decide_and_record(release_id="r", gate_result={"decision": "FAIL"}, candidate=B(), baseline_entry=reg.by_label(),
                          registry=reg, audit_path=tmp_path / "a.jsonl", policy=policy, dataset_version="d",
                          evidence={}, actor="me", override={**OVERRIDE, "ticket": ""})
    assert reg.registered == 0 and reg.prod == 1


# ---------- psi ----------
def test_psi_zero_for_identical_and_positive_otherwise():
    e = {"a": 0.5, "b": 0.5}
    assert psi(e, e) == 0
    assert psi(e, {"a": 0.9, "b": 0.1}) > 0.2


def test_psi_handles_missing_category():
    assert psi({"a": 1.0}, {"b": 1.0}) > 0.2
