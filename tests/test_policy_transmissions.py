"""The openHop catalogue's mesh transmission checks (docs/plugin-testing.md#mesh-transmissions), run against
Porchlight's real porch and speaker with a simulated companion. The companion records every packet handed off for
transmission (POST /api/companion/send_channel_message); nothing reaches a radio.

| Check | Expected |
| Fresh settings, then a permitted send | Announcements off by default; the send goes to #porchlight (slot 1), unscoped |
| Simultaneous sends, sustained for a full window | Within the per-answer cap (3) and the plugin-wide cap (30/hour) |
| A duplicate event; output fed back to input | No duplicate answer, no loop |
| Delivery fails; restart with work in flight | No retry, no queue, no burst on recovery; the cap survives |
| Turn off with a send queued, then another ask | Neither reaches the radio |
"""
import threading
import time
from types import SimpleNamespace

from porchlight import porch as pc
from porchlight import speaker as sp
from porchlight.core import Store

from test_porchlight import MANY, VIEW

FAST = {"reply_hop_seconds": 0, "reply_jitter_seconds": 0, "part_gap_s": 0, "confirm_wait_s": 0,
        "announce_delay_min": 0, "announce_delay_max": 0}


class Companion:
    """openHop's API as the porch sees it. Every send is recorded; fail=True makes delivery fail."""
    token = "t"

    def __init__(self, fail=False):
        self.sent, self.attempts, self.fail = [], 0, fail
        self.lock = threading.Lock()

    def call(self, method, path, body=None, **q):
        if path == "/api/companion/send_channel_message":
            with self.lock:
                self.attempts += 1
                if self.fail:
                    raise OSError("companion unreachable")
                self.sent.append(dict(body))
            return {"sent": True}
        return {}


def setup(tmp_path, view=VIEW, companion=None, **cfg):
    porch = pc.Porch(tmp_path)
    porch.configure({"max_posts_per_hour": 30, "settle_s": 0}, companion or Companion())  # settle_s: no packet log to re-read
    porch.s.update(lit=True, port=5060, area="Springfield, IL")
    porch.quiet_air = lambda *a, **k: None   # no radio to listen to
    porch.check = lambda: porch.lit           # the companion's slot always holds #porchlight
    s = sp.Speaker(tmp_path, porch, Store(), lambda: view)
    s.configure({**FAST, **cfg})
    return s, porch, porch.api


def knock(s, who, text="porchlight", hops=1):
    s.hear({"t": time.time(), "sender": who, "text": text, "hops": hops})


def settle(api, quiet=0.6, limit=20):
    """Wait until no packet has been handed off for `quiet` seconds."""
    end, last, n = time.time() + limit, time.time(), -1
    while time.time() < end:
        if len(api.sent) != n:
            n, last = len(api.sent), time.time()
        elif time.time() - last >= quiet:
            return
        time.sleep(0.05)


# 1. Fresh settings, then a permitted send
def test_fresh_settings_announce_nothing_and_an_answer_goes_to_porchlight(tmp_path):
    s, porch, api = setup(tmp_path)
    now = time.time()
    s.st["since"] = now - sp.WARMUP - 600
    s.store.channels = {"#tornadowatch": SimpleNamespace(key="#tornadowatch", kind="hashtag", found_at=None,
                                                         msgs=[{"t": now - 30, "sender": "a"}])}
    s.consider_news()
    time.sleep(0.5)
    assert api.sent == []                                  # unsolicited announcements are off by default
    knock(s, "Visitor")
    settle(api)
    assert api.sent and all(b["channel_idx"] == pc.SLOT and b["companion_name"] == pc.IDENTITY for b in api.sent)
    assert all(set(b) == {"channel_idx", "text", "companion_name"} for b in api.sent)  # default: unscoped flood


def test_with_a_region_scope_every_send_carries_it(tmp_path):
    s, porch, api = setup(tmp_path)
    porch.cfg["region_scope"] = "in"
    knock(s, "Visitor")
    settle(api)
    assert api.sent and all(b.get("flood_scope_key") == pc.scope_key("in") for b in api.sent)


# 2. Simultaneous sends across users, sustained for a full rate-limit window
def test_many_visitors_at_once_stay_within_both_caps(tmp_path):
    s, porch, api = setup(tmp_path, view=MANY, top_count=8)   # long lists: every answer wants several posts
    threads = [threading.Thread(target=knock, args=(s, f"Visitor{i}")) for i in range(40)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    settle(api, quiet=1.0, limit=40)
    first_window = len(api.sent)
    assert first_window <= 30                                  # plugin-wide: 30 an hour
    answers = [b["text"] for b in api.sent]
    starts = [i for i, t in enumerate(answers) if t.startswith("@[")]
    sizes = [b - a for a, b in zip(starts, starts[1:] + [len(answers)])]
    assert sizes and max(sizes) <= 3                           # per action: at most 3 posts
    assert all(n == int(answers[i].split(" ")[1].split("/")[1]) for i, n in zip(starts, sizes) if n > 1)  # no half answers
    # still inside the hour: more asks send nothing
    for i in range(40, 60):
        knock(s, f"Visitor{i}")
    settle(api, quiet=1.0)
    assert len(api.sent) == first_window
    # an hour later the cap has room again, and only up to it
    porch.sent = [(t - 3601, x) for t, x in porch.sent]
    for i in range(60, 100):
        knock(s, f"Visitor{i}")
    settle(api, quiet=1.0, limit=40)
    assert len(api.sent) - first_window <= 30


def test_announcements_turned_on_count_toward_the_same_caps(tmp_path):
    s, porch, api = setup(tmp_path, announce=True)
    now = time.time()
    s.st["since"] = now - sp.WARMUP - 600
    s.store.channels = {f"#new{i}": SimpleNamespace(key=f"#new{i}", kind="hashtag", found_at=None,
                                                    msgs=[{"t": now - 30, "sender": "a"}]) for i in range(5)}
    s.consider_news()
    settle(api, quiet=1.0, limit=30)
    assert len(api.sent) == 2                                  # 2 an hour, however many channels are news
    assert len(porch.sent) == 2                                # and they count toward the 30


# 3. A duplicate event, and output fed back into input
def test_a_duplicate_knock_gets_one_answer_and_our_own_posts_get_none(tmp_path):
    s, porch, api = setup(tmp_path)
    s.mark_greeted("Visitor")
    msg = {"t": time.time(), "sender": "Visitor", "text": "porchlight", "hops": 1}
    s.hear(msg)
    s.hear(dict(msg))                                          # the same message heard again via another repeater
    settle(api)
    first = len(api.sent)
    assert first >= 1 and sum(b["text"].startswith("@[Visitor]") for b in api.sent) == 1
    for b in list(api.sent):                                   # our answer comes back on air
        s.hear({"t": time.time(), "sender": pc.NODE_NAME, "text": b["text"], "hops": 2})
    s.hear({"t": time.time(), "sender": pc.NODE_NAME, "text": "porchlight", "hops": 2})  # another porch
    settle(api)
    assert len(api.sent) == first                              # no loop, no porch answering a porch


# 4. Delivery interrupted; restart with work in flight
def test_failed_delivery_is_not_retried_and_a_restart_releases_nothing(tmp_path):
    s, porch, api = setup(tmp_path, companion=Companion(fail=True))
    knock(s, "Visitor")
    time.sleep(1.0)
    attempts = api.attempts
    assert 1 <= attempts <= 3 and api.sent == []               # one attempt per post of the answer, none repeated
    time.sleep(1.0)
    assert api.attempts == attempts                            # no retry later either
    # a restart: a new porch and speaker on the same data, with a working companion
    good = Companion()
    s2, porch2, _ = setup(tmp_path, companion=good)
    time.sleep(1.0)
    assert good.sent == []                                     # nothing was queued to release


def test_the_hourly_cap_survives_a_restart(tmp_path):
    s, porch, api = setup(tmp_path, max_parts_per_answer=1)
    porch.cfg["max_posts_per_hour"] = 2
    for who in ("A", "B", "C"):
        knock(s, who)
        settle(api)
    assert len(api.sent) == 2
    good = Companion()
    s2, porch2, _ = setup(tmp_path, companion=good, max_parts_per_answer=1)
    porch2.cfg["max_posts_per_hour"] = 2
    knock(s2, "D")
    settle(good)
    assert good.sent == []


# 5. Turn off with a send queued, then another ask
def test_turn_off_stops_a_queued_answer_and_a_new_ask(tmp_path):
    s, porch, api = setup(tmp_path, reply_hop_seconds=0.5)
    knock(s, "Visitor", hops=3)                                # waits 1.5 s for nearer porches before answering
    time.sleep(0.2)
    porch.go_dark("Turned off by its owner")                   # Turn off completes while the answer waits
    knock(s, "Another", hops=0)
    time.sleep(2.5)
    assert api.sent == []
