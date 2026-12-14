"""0.13.0: people suggest region scope names (`porchlight region <name>`). Every porch that hears one tests it against
the scoped packets it kept and remembers it; one answers. Each mesh learns the scopes really in use, with no central list."""
import os
import time

import pytest

from porchlight import regions as rg
from porchlight import speaker as sp
from porchlight.core import Store

from test_porchlight import FakePorch, VIEW, hear

FAST = {"reply_hop_seconds": 0, "reply_jitter_seconds": 0, "part_gap_s": 0, "confirm_wait_s": 0}


def scoped(region, ptype=5):
    """An unknown scoped packet as regions.json keeps it, from a region named `region`."""
    payload = os.urandom(24)
    code = rg.transport_code(rg.region_key(region), ptype, payload)
    return {"t": time.time() - 600, "code": f"{code:04x}", "type": ptype, "payload": payload.hex(),
            "rssi": -90, "snr": 5, "path": "[]"}


def regions_with(tmp_path, *names, carried=()):
    r = rg.Regions(tmp_path / "regions.json")
    for i, n in enumerate(names):
        h = f"H{i}"
        r.unknown[h] = scoped(n)
        r.hits[h] = [r.unknown[h]["t"], rg.UNKNOWN]
    r.keys = [{"name": n, "created_at": 0, "key": rg.region_key(n)} for n in carried]
    return r


def test_a_suggested_name_names_the_packets_already_heard(tmp_path):
    r = regions_with(tmp_path, "in-ind", "in-ind", "oh")
    res = r.suggest("in-ind")
    assert res == {"name": "in-ind", "result": "matched", "count": 2}
    assert r.view()["top"] == [{"name": "in-ind", "count": 2}] and r.view()["unknown"] == 1
    assert len(r.unknown) == 1 and "in-ind" in r.first_heard


def test_a_name_written_in_capitals_still_matches_its_lower_case_region(tmp_path):
    r = regions_with(tmp_path, "in-ind")
    assert r.suggest("#IN-IND")["result"] == "matched" and "in-ind" in r.learned


def test_a_name_with_no_traffic_yet_is_noted_and_names_later_packets(tmp_path):
    r = regions_with(tmp_path, "oh")
    assert r.suggest("in-laf") == {"name": "in-laf", "result": "noted", "count": 0}
    assert "in-laf" in {k["name"] for k in r._all_keys()}  # the next refresh tests new packets against it


def test_a_region_this_repeater_carries_is_reported_not_learned(tmp_path):
    r = regions_with(tmp_path, carried=("in",))
    r.hits["X"] = [time.time(), "in"]
    assert r.suggest("in") == {"name": "in", "result": "carried", "count": 1}
    assert r.learned == {}


def test_suggesting_again_is_known(tmp_path):
    r = regions_with(tmp_path, "in-ind")
    r.suggest("in-ind")
    assert r.suggest("in-ind")["result"] == "known"


@pytest.mark.parametrize("bad", ["", "   ", "a b", "x" * 31, "in!d", None])
def test_something_that_is_not_a_region_name_is_ignored(tmp_path, bad):
    assert regions_with(tmp_path).suggest(bad) is None


def test_learned_regions_survive_a_restart(tmp_path):
    r = regions_with(tmp_path, "in-ind")
    r.suggest("in-ind")
    r.suggest("in-laf")
    again = rg.Regions(tmp_path / "regions.json")
    assert set(again.learned) == {"in-ind", "in-laf"}
    assert [x["name"] for x in again.view()["learned"]] and again.view()["top"][0]["name"] == "in-ind"


def test_the_learned_list_is_bounded_and_keeps_names_that_matched(tmp_path, monkeypatch):
    monkeypatch.setattr(rg, "MAX_LEARNED", 5)
    r = regions_with(tmp_path, "real")
    r.suggest("real")
    for i in range(10):
        r.suggest(f"junk{i}", now=time.time() + i)
    assert len(r.learned) == 5 and "real" in r.learned


# ---- on air ----

def speaker(tmp_path, r, **cfg):
    s = sp.Speaker(tmp_path, FakePorch(), Store(), lambda: VIEW)
    s.configure({**FAST, **cfg})
    s.regions = r
    return s


def test_porchlight_region_name_is_learned_and_answered(tmp_path):
    r = regions_with(tmp_path, "in-ind", "in-ind")
    s = speaker(tmp_path, r)
    out = hear(s, "Visitor", "porchlight region in-ind")
    assert out == ["@[Visitor] Region in-ind learned: 2 scoped packets heard here"]
    assert "in-ind" in r.learned


def test_scope_works_too_and_up_to_three_names(tmp_path):
    r = regions_with(tmp_path, "in-ind")
    s = speaker(tmp_path, r)
    out = hear(s, "Visitor", "porchlight scope in-ind in-laf")
    assert out == ["@[Visitor] Region in-ind learned: 1 scoped packets heard here; Region in-laf noted, none heard here yet"] \
        or out[0].startswith("@[Visitor] 1/")
    assert {"in-ind", "in-laf"} <= set(r.learned)


def test_the_plural_still_asks_for_the_list_and_learns_nothing(tmp_path):
    r = regions_with(tmp_path, "in-ind")
    s = speaker(tmp_path, r)
    out = hear(s, "Visitor", "porchlight regions please")
    assert out and "Region please" not in " ".join(out) and r.learned == {}


def test_a_far_suggestion_is_learned_but_not_answered(tmp_path):
    r = regions_with(tmp_path, "in-ind")
    s = speaker(tmp_path, r)
    assert hear(s, "Far", "porchlight region in-ind", hops=6) == []
    assert "in-ind" in r.learned


def test_far_names_are_learned_but_not_answered(tmp_path):
    s = speaker(tmp_path, regions_with(tmp_path))
    assert hear(s, "Far", "#tornadowatch", hops=6) == []
    assert "#tornadowatch" in s.store.submitted


def test_a_far_knock_is_not_answered(tmp_path):
    s = speaker(tmp_path, regions_with(tmp_path))
    assert hear(s, "Far", "porchlight", hops=6) == [] and hear(s, "Far", "porchlight regions", hops=6) == []


@pytest.mark.parametrize("text", ["Region in-ind learned: 2 scoped packets heard here",
                                  "Region in-ind: 3 scoped packets heard here in 72h",
                                  "Region in-laf noted, none heard here yet",
                                  "Region in known here, none heard in 72h"])
def test_another_porch_recognises_a_regions_answer(text):
    m = sp.OTHER_ADD_RE.match(f"@[Visitor] {text}")
    assert m and m.group(1) == "Visitor"


def test_suggestions_share_the_10_an_hour_limit_with_names(tmp_path):
    r = regions_with(tmp_path)
    s = speaker(tmp_path, r)
    s.adds["visitor"] = [time.time()] * 10
    assert hear(s, "Visitor", "porchlight region in-x") == []


# ---- start-up: the regions carried here are known before the first suggestion can be heard ----

class KeysApi:
    def __init__(self, names):
        import base64
        self.keys = [{"name": "#" + n, "transport_key": base64.b64encode(rg.region_key(n)).decode(), "created_at": 1}
                     for n in names]


def test_a_carried_name_suggested_before_the_first_refresh_is_dropped_by_it(tmp_path, monkeypatch):
    r = regions_with(tmp_path)
    assert r.suggest("ysb")["result"] == "noted"           # the race: no carried list yet
    api = KeysApi(["ysb", "in"])
    monkeypatch.setattr(r, "_get", lambda base, token, path, **q: api.keys if path == "/api/transport_keys" else [])
    r.update("http://x", "t")
    assert "ysb" not in r.learned and r.suggest("ysb")["result"] == "carried"
    assert "ysb" not in rg.Regions(tmp_path / "regions.json").learned


def test_the_carried_regions_load_before_the_packet_log_is_read(tmp_path, monkeypatch):
    from porchlight import main as pm
    w = pm.Watcher(tmp_path)
    order = []
    monkeypatch.setattr(w, "_token", lambda: "t")
    monkeypatch.setattr(w.regions, "update", lambda *a, **k: order.append("regions") or False)
    monkeypatch.setattr(w, "poll", lambda: order.append("poll"))
    w.poll_once()
    assert order == ["regions", "poll"]


def test_help_tells_people_about_region_scopes(tmp_path):
    s = speaker(tmp_path, regions_with(tmp_path))
    hear(s, "Visitor", "help")
    time.sleep(0.3)
    text = " ".join(s.porch.said)
    assert "porchlight regions" in text and "porchlight region <name>" in text
    assert len(s.porch.said) <= 3
