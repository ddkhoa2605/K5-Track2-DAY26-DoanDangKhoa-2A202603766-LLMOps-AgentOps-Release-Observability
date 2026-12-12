"""Test B1 của riêng tôi: StickyRouter phải gán cohort MỘT LẦN cho mỗi session."""

from lab.canary import StickyRouter

SESSIONS = [f"ticket-{i}" for i in range(300)]


def test_assignment_is_sticky_when_percent_grows():
    r = StickyRouter()
    r.set_percent(5)
    first = {s: r.assign(s) for s in SESSIONS}
    for pct in (25, 50):
        r.set_percent(pct)
        assert {s: r.assign(s) for s in SESSIONS} == first   # ticket đang mở không đổi bundle


def test_would_fail_if_assign_redrew_every_turn():
    """Session stable lúc 5% mà bucket < 50 sẽ thành canary nếu bốc thăm lại khi tăng lên 50%."""
    r = StickyRouter()
    r.set_percent(5)
    stable_low_bucket = [s for s in SESSIONS if r.assign(s) == "stable" and r.bucket(s) < 50]
    assert stable_low_bucket, "cần có session thuộc trường hợp này để test có ý nghĩa"
    r.set_percent(50)
    assert all(r.assign(s) == "stable" for s in stable_low_bucket)


def test_new_sessions_follow_current_percent():
    r = StickyRouter()
    r.set_percent(0)
    assert all(r.assign(s) == "stable" for s in SESSIONS[:50])
    r.set_percent(100)
    assert all(r.assign(s) == "canary" for s in SESSIONS[50:100])   # session mới theo tỉ lệ mới


def test_abort_returns_sorted_canary_sessions_and_routes_new_to_stable():
    r = StickyRouter()
    r.set_percent(100)
    for s in ("b", "a", "c"):
        r.assign(s)
    r.set_percent(0)
    r.assign("stable-one")
    drained = r.abort()
    assert drained == ["a", "b", "c"]
    assert r.canary_percent == 0 and r.aborted
    assert r.assign("brand-new") == "stable"
    assert r.assign("a") == "canary"          # session cũ được drain có kiểm soát, không bị đổi đột ngột


def test_end_session_releases_assignment():
    r = StickyRouter()
    r.set_percent(100)
    assert r.assign("x") == "canary"
    r.end_session("x")
    r.set_percent(0)
    assert r.assign("x") == "stable"          # đã đóng ticket nên được bốc thăm lại như session mới
