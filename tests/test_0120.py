"""0.12.0: owner-set top list (issue #1), announcements that say why (issue #2), clearer dashboard instructions (issue #3)."""

import threading
import time
from types import SimpleNamespace

from porchlight import porch as pc
from porchlight import speaker as sp
from porchlight.core import Store

from test_porchlight import VIEW, FakePorch, fits, hear_all
from test_review_fixes_2 import GatedApi


def make(tmp_path, **cfg):
    s = sp.Speaker(tmp_path, FakePorch(), Store(), lambda: VIEW)
    s.configure({"reply_hop_seconds": 0, "reply_jitter_seconds": 0, "part_gap_s": 0, "confirm_wait_s": 0, **cfg})
    return s


# ---- issue #1: how many busiest channels ----

def test_top_count_is_the_owners_choice_held_to_1_to_10(tmp_path):
    for given, held in ((2, 3), (50, 10), (0, 3), (-3, 3), ("7", 7), ("abc", 4), (None, 4), ("", 4), (5.9, 5)):
        assert make(tmp_path, top_count=given).n("top_count") == held, given
    assert make(tmp_path, top_hours=9999).top_hours == 168 and make(tmp_path, top_hours=1).top_hours == 6


def test_the_knock_answer_lists_top_count_channels_then_the_bot_channels(tmp_path):
    s = make(tmp_path, top_count=3)
    s.mark_greeted("Regular")
    out = " ".join(hear_all(s, "Regular", "porchlight"))
    assert "Busiest, 7 days: #test 40, #wx 12, #echo 5, #wardriving (bots)" in out
    s = make(tmp_path, top_count=3)
    out = " ".join(hear_all(s, "Visitor", "porchlight"))  # the welcome lists the same channels
    assert "Active near Springfield, IL: #test, #wx, #echo" in out and "#wardriving (bots)" in out and "#nky," not in out


# ---- issue #2: announcements say why ----

def test_an_announcement_says_why_in_the_shape_older_porches_recognise(tmp_path):
    s = make(tmp_path)
    first = s.announce_text("#tenntalk", ("first", 0))
    back = s.announce_text("#tenntalk", ("back", 9.6))
    assert first == "#tenntalk (heard for the first time near Springfield, IL)"
    assert back == "#tenntalk (heard again near Springfield, IL after 9 days)"
    for text in (first, back):
        assert fits(text)
        assert sp.OTHER_ANNOUNCE_RE.match(text).group(1) == "#tenntalk"  # 0.11.x porches dedupe on this
        assert s.looks_like_a_porch(text) and not s.bare_names(text)  # and never take it for a knock or names
    s.porch.area = "R" * 70
    assert s.announce_text("#" + "x" * 30, ("first", 0)) == "#" + "x" * 30 + " (" + "R" * 70 + ")"
    s.porch.area = ""
    assert s.announce_text("#a", ("first", 0)) == "#a (heard for the first time here)"


def news_speaker(tmp_path, monkeypatch, **cfg):
    s = make(tmp_path, **{"announce": True, **cfg})  # announcements are off by default since 0.12.1: these tests turn them on
    now = time.time()
    s.st["since"] = now - sp.WARMUP - 600
    gap = 9 * sp.DAY
    s.store.channels = {
        "#first": SimpleNamespace(key="#first", kind="hashtag", found_at=None, msgs=[{"t": now - 30, "sender": "a"}]),
        "#back": SimpleNamespace(key="#back", kind="hashtag", found_at=None,
                                 msgs=[{"t": now - 30, "sender": "a"}, {"t": now - 30 - gap, "sender": "b"}]),
        "#named": SimpleNamespace(key="#named", kind="discovered", found_at=now - 60,
                                  msgs=[{"t": now - 600, "sender": "a"}, {"t": now - 900, "sender": "b"}]),
        "#chatty": SimpleNamespace(key="#chatty", kind="hashtag", found_at=None,
                                   msgs=[{"t": now - 30, "sender": "a"}, {"t": now - 90, "sender": "b"}]),
    }
    spawned = []
    monkeypatch.setattr(s, "_spawn", lambda fn, *a: spawned.append((a[0], a[2][0])))
    return s, spawned


def test_news_is_first_heard_or_back_after_quiet_and_ordinary_chat_is_not(tmp_path, monkeypatch):
    s, spawned = news_speaker(tmp_path, monkeypatch, announce_per_hour=4)  # this test is about what is news, not the cap
    s.consider_news()
    assert sorted(spawned) == [("#back", "back"), ("#first", "first"), ("#named", "first")]


def test_an_announcement_another_porch_makes_while_we_wait_for_quiet_air_is_not_repeated(tmp_path):
    p = pc.Porch(tmp_path)
    p.configure({"max_posts_per_hour": 30, "settle_s": 0}, GatedApi())
    p.s.update(lit=True, port=5060)
    p.check = lambda: True
    s = sp.Speaker(tmp_path, p, Store(), lambda: {})
    s.configure({"announce_delay_min": 0, "announce_delay_max": 0, "announce": True})
    s.porch.s["area"] = "Fishers, IN"
    waits = []

    def quiet_air(*a):  # the other porch's post is heard (and decoded) during our quiet-air wait
        waits.append(1)
        if len(waits) == 1:
            s._note_other("#tenntalk (South Indianapolis)")

    p.quiet_air = quiet_air
    claimed = time.time() - 1
    s.pending.add("#tenntalk")
    s._announce("#tenntalk", claimed, ("first", 0))
    assert p.api.sends == [] and len(waits) == 2 and "#tenntalk" not in s.pending
    # with nobody else announcing it, it goes out once, saying why
    p.quiet_air = lambda *a: None
    s._announce("#cha-test", time.time(), ("first", 0))
    assert p.api.sends == ["#cha-test (heard for the first time near Fishers, IN)"]


def test_answers_are_not_held_back_by_the_announcement_recheck(tmp_path):
    p = pc.Porch(tmp_path)
    p.configure({"max_posts_per_hour": 30, "settle_s": 30}, GatedApi())  # a settle wait would block for 30 s
    p.s.update(lit=True, port=5060)
    p.check, p.quiet_air = (lambda: True), (lambda *a: None)
    t = time.time()
    assert p.say("@[Ann] Busiest, 3 days: #test 4")
    assert time.time() - t < 2


def test_old_saved_defaults_follow_the_new_ones_until_the_owner_saves_their_own(tmp_path):
    s = make(tmp_path, top_hours=72, newest_days=7)  # what 0.11.x wrote into every install
    assert s.top_hours == 168 and s.span() == "7 days" and s.n("newest_days") == 3
    s = make(tmp_path, top_hours=72, newest_days=7, answers_saved=True)  # chosen on the porch page: kept
    assert s.top_hours == 72 and s.n("newest_days") == 3  # newest_days isn't on the page: still the new default
    s = make(tmp_path, top_hours=24)
    assert s.top_hours == 24


def test_new_channels_cover_the_last_3_days(tmp_path):
    now = time.time()
    view = {"channels": [
        {"key": "#fresh", "name": "#fresh", "kind": "discovered", "found_at": now - 2 * sp.DAY, "last": now, "msgs": []},
        {"key": "#older", "name": "#older", "kind": "discovered", "found_at": now - 4 * sp.DAY, "last": now, "msgs": []}]}
    s = sp.Speaker(tmp_path, FakePorch(), Store(), lambda: view)
    s.configure({})
    assert s.newest_text(4) == "New in 3 days: #fresh"


def test_3_is_the_least_an_owner_can_set_not_how_many_must_show(tmp_path):
    view = {"channels": [{"key": "#only", "name": "#only", "kind": "hashtag", "found_at": None, "last": time.time(),
                          "msgs": [{"t": time.time() - 60, "sender": "a", "text": "hi"}]}]}
    s = sp.Speaker(tmp_path, FakePorch(), Store(), lambda: view)
    s.configure({"top_count": 1})
    assert s.n("top_count") == 3 and s.top_text() == "Busiest, 7 days: #only 1"


def test_a_channel_with_more_messages_than_are_kept_shows_100_plus_and_ranks_first(tmp_path):
    now = time.time()
    def ch(name, n, people, spread_s, bots=0):
        msgs = [{"t": now - i * spread_s / max(1, n + bots), "sender": f"p{i % people}", "text": "x"} for i in range(n)]
        msgs += [{"t": now - 30, "sender": "Our Bot", "text": "x"}] * bots
        return {"key": name, "name": name, "kind": "hashtag", "found_at": None, "last": now, "msgs": msgs[-100:]}
    view = {"channels": [
        ch("#test", 56, 9, 2.4 * sp.DAY, bots=44),   # 100 kept but 44 are a bot's: 56 people's posts, an exact count
        ch("#bot", 80, 3, 6 * sp.DAY),              # 80 of its 100 in the week: an exact count
        ch("#chat", 100, 20, 3 * sp.DAY),           # full too, more people: first
        ch("#quiet", 4, 2, sp.DAY)]}
    view["channels"][1]["msgs"] += [{"t": now - 10 * sp.DAY, "sender": "old", "text": "x"}] * 20
    s = sp.Speaker(tmp_path, FakePorch(), Store(), lambda: view)
    s.configure({"ignore_names": ["Our Bot"]})
    # bot posts decide neither the count nor the 100+ (README; catalogue review of 0.12.0, fixed in 0.12.1)
    assert s.top_text() == "Busiest, 7 days: #chat 100+, #bot 80, #test 56, #quiet 4"
