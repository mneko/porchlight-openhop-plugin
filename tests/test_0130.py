"""0.13.0: the catalogue review of 0.12.0 (a late Save relit the porch; bot posts decided 100+) and the catalogue's
airtime safeguards (a reply hop limit, an announcement cap with an owner switch)."""
import time

import pytest

from porchlight import main as pm
from porchlight import speaker as sp
from porchlight.core import Store

from test_porchlight import FakePorch, hear
from test_0120 import make, news_speaker

ROOT = pm.Path(__file__).resolve().parents[1]


class AnnouncingPorch(FakePorch):
    def say(self, text, quiet_s=5, max_s=20, **kw):  # announcements pass still=
        self.said.append(text)
        return True


# ---- review issue 1: a Save that finishes after Turn off must not light the porch again ----

def test_request_ids_compare_as_numbers():
    assert pm.newer_request("2000", "1000") and not pm.newer_request("1000", "2000")
    assert not pm.newer_request("1000", "1000")
    assert pm.newer_request("1000", None) and pm.newer_request("abc", "1000")  # odd ids: any change is new


def watcher(tmp_path, monkeypatch):
    w = pm.Watcher(tmp_path)
    lit = []
    monkeypatch.setattr(w.porch, "light", lambda: lit.append(True))
    monkeypatch.setattr(w.porch, "check", lambda: True)
    return w, lit


def run(w, req):
    w.cfg = {"light_request": req}
    w.porch_requests()
    for _ in range(100):  # Light runs on its own thread
        if not w._lighting:
            break
        time.sleep(0.01)


def test_a_late_save_writes_back_an_older_light_and_the_porch_stays_dark(tmp_path, monkeypatch):
    w, lit = watcher(tmp_path, monkeypatch)
    run(w, {"id": "1000", "action": "light"})          # lit by its owner
    assert lit == [True]
    run(w, {"id": "2000", "action": "off"})            # then turned off
    assert w.porch.view()["done_request"] == "2000" and not w.porch.lit
    run(w, {"id": "1000", "action": "light"})          # a Save that read the settings before Turn off lands now
    assert lit == [True] and not w.porch.lit and w.porch.view()["done_request"] == "2000"
    run(w, {"id": "3000", "action": "light"})          # only the owner lighting it again does
    assert lit == [True, True]


def test_the_older_request_is_still_ignored_after_a_restart(tmp_path, monkeypatch):
    w, lit = watcher(tmp_path, monkeypatch)
    run(w, {"id": "2000", "action": "off"})
    w2, lit2 = watcher(tmp_path, monkeypatch)          # porch.json keeps the last request handled
    run(w2, {"id": "1000", "action": "light"})
    assert lit2 == []


def test_the_page_makes_request_ids_that_only_go_up():
    page = (pm.Path(__file__).resolve().parents[1] / "plugin" / "ui" / "index.html").read_text()
    assert "String(Math.max(Date.now(), seen + 1))" in page


# ---- review issue 2: posts from ignored senders and porches decide neither count nor 100+ ----

@pytest.mark.parametrize("bot", ["Our Bot", "Porchlight"])
def test_mostly_bot_channels_do_not_push_a_people_channel_off_the_list(tmp_path, bot):
    now = time.time()

    def ch(name, people_posts, bot_posts):
        msgs = [{"t": now - 60 - i, "sender": f"p{i % 7}", "text": "x"} for i in range(people_posts)]
        msgs += [{"t": now - 30 - i, "sender": bot, "text": "x"} for i in range(bot_posts)]
        return {"key": name, "name": name, "kind": "hashtag", "found_at": None, "last": now, "msgs": msgs[-100:]}

    view = {"channels": [ch(f"#mostlybots{i}", 1, 99) for i in range(3)] + [ch("#humanactive", 99, 0)]}
    s = sp.Speaker(tmp_path, FakePorch(), Store(), lambda: view)
    s.configure({"ignore_names": ["Our Bot"], "top_count": 3})
    assert s.top_text().startswith("Busiest, 7 days: #humanactive 99, #mostlybots")
    assert "100+" not in s.top_text()


def test_a_full_channel_of_people_still_shows_100_plus(tmp_path):
    now = time.time()
    msgs = [{"t": now - 60 - i, "sender": f"p{i % 9}", "text": "x"} for i in range(100)]
    view = {"channels": [{"key": "#busy", "name": "#busy", "kind": "hashtag", "found_at": None, "last": now, "msgs": msgs}]}
    s = sp.Speaker(tmp_path, FakePorch(), Store(), lambda: view)
    s.configure({})
    assert s.top_text() == "Busiest, 7 days: #busy 100+"


# ---- safeguard: answer only knocks from within max_reply_hops (0, 2, 4 default, 6 or 8) ----

@pytest.mark.parametrize("hops,answered", [(0, True), (1, True), (4, True), (5, False), (None, False)])
def test_knocks_are_answered_within_4_hops_by_default(tmp_path, hops, answered):
    s = make(tmp_path)
    assert bool(hear(s, "Visitor", "porchlight", hops=hops)) is answered


def test_a_direct_knock_is_answered_at_zero_hops(tmp_path):
    s = make(tmp_path, max_reply_hops=0)
    assert hear(s, "Neighbour", "porchlight", hops=0)
    assert not hear(s, "Further", "porchlight", hops=1)


@pytest.mark.parametrize("setting,limit", [(8, 8), (20, 8), (6, 6), (5, 4), (3, 2), (1, 0), (-3, 0), ("x", 4), (None, 4)])
def test_the_limit_is_0_2_4_6_or_8(tmp_path, setting, limit):
    s = make(tmp_path, max_reply_hops=setting)
    assert s.reply_hops() == limit


def test_8_hops_is_answered_when_the_owner_allows_it(tmp_path):
    s = make(tmp_path, max_reply_hops=8)
    assert hear(s, "Downtown", "porchlight", hops=8)
    assert not hear(s, "Further", "porchlight", hops=9)


def test_a_lowered_limit_is_kept(tmp_path):
    s = make(tmp_path, max_reply_hops=2)
    assert hear(s, "Near", "porchlight", hops=2)
    assert not hear(s, "Further", "porchlight", hops=3)


def test_names_sent_from_too_far_get_no_answer(tmp_path):
    s = make(tmp_path)
    assert not hear(s, "Far", "#tornadowatch", hops=6)


# ---- safeguard: announcements have their own cap (2 an hour, 6 a day) and an owner switch ----

def test_fresh_settings_announce_nothing(tmp_path, monkeypatch):
    # catalogue policy: unsolicited announcements are off by default
    import json as _j
    defaults = _j.loads((ROOT / "plugin" / "config.default.json").read_text())
    assert defaults["announce"] is False
    s, spawned = news_speaker(tmp_path, monkeypatch, announce=None)  # nothing saved: the default applies
    s.consider_news()
    assert spawned == []


def test_announcements_are_capped_at_2_an_hour_once_turned_on(tmp_path, monkeypatch):
    s, spawned = news_speaker(tmp_path, monkeypatch)  # three channels are news
    s.consider_news()
    assert len(spawned) == 2


def test_the_owner_can_turn_announcements_off(tmp_path, monkeypatch):
    s, spawned = news_speaker(tmp_path, monkeypatch, announce=False)
    s.consider_news()
    assert spawned == []


def test_the_daily_announcement_cap_counts_what_was_sent(tmp_path, monkeypatch):
    s, spawned = news_speaker(tmp_path, monkeypatch)
    now = time.time()
    s.st["ann_sent"] = [now - 5 * 3600 - i for i in range(6)]  # 6 in the last day, none in the last hour
    s.consider_news()
    assert spawned == []
    s.st["ann_sent"] = [now - 25 * 3600] * 6                   # a day ago: those no longer count
    s.consider_news()
    assert len(spawned) == 2


def test_a_sent_announcement_is_counted_and_survives_a_restart(tmp_path):
    s = make(tmp_path, announce=True, announce_delay_min=0, announce_delay_max=0)
    s.porch = AnnouncingPorch()
    s.pending.add("#tornadowatch")
    s._announce("#tornadowatch", time.time())
    assert s.porch.said and len(s.st["ann_sent"]) == 1
    again = sp.Speaker(tmp_path, FakePorch(), Store(), lambda: {})
    again.configure({"announce": True})
    assert again.announce_left() == 1  # 2 an hour, 1 used


def test_an_announcement_waiting_its_turn_is_dropped_once_the_cap_is_used(tmp_path):
    s = make(tmp_path, announce=True, announce_delay_min=0, announce_delay_max=0)
    s.porch = AnnouncingPorch()
    s.st["ann_sent"] = [time.time() - 60, time.time() - 120]
    s._announce("#late", time.time())
    assert s.porch.said == []


# ---- what's new: release notes travel with the code and show on the porch page ----

import json
import shutil
import subprocess

from porchlight import __version__, notes

ROOT = pm.Path(__file__).resolve().parents[1]


def test_the_installed_versions_notes_are_found():
    assert notes.section(__version__), "CHANGELOG.md needs a section for the version being released"
    v = notes.view()
    assert v["version"] == __version__ and "Turn off stays off" in v["notes"] and v["all"].startswith("https://")


def test_a_section_stops_at_the_next_version():
    text = "# Changelog\n\n## 1.1\n\n- new\n\n## 1.0\n\n- old\n"
    assert notes.section("1.1", text) == "- new" and notes.section("1.0", text) == "- old"
    assert notes.section("2.0", text) == ""


def test_the_packaged_changelog_is_the_one_in_the_repository():
    packaged = ROOT / "porchlight" / "CHANGELOG.md"
    assert packaged.read_text() == (ROOT / "CHANGELOG.md").read_text()
    assert 'porchlight = ["CHANGELOG.md"]' in (ROOT / "pyproject.toml").read_text()


def test_the_runtime_view_carries_the_notes(tmp_path):
    w = pm.Watcher(tmp_path)
    w.save(force=True)
    assert w.latest["release"]["version"] == __version__ and w.latest["release"]["notes"]


NOTES_HARNESS = r"""
const mk = (tag) => ({ tag, children: [], attrs: {}, append(...c) { this.children.push(...c); } });
const document = { createTextNode: (t) => ({ text: t }) };
const el = (tag, cls, text) => { const e = mk(tag); if (text != null) e.children.push({ text }); return e; };
const show = (n) => n.text != null ? n.text : `<${n.tag}${n.href ? " href=" + n.href : ""}>${n.children.map(show).join("")}</${n.tag}>`;
Object.defineProperty(Object.prototype, "href", { set(v) { Object.defineProperty(this, "href", { value: v, enumerable: true }); }, configurable: true });
BLOCK
console.log(JSON.stringify(renderNotes(process.argv[process.argv.length - 1]).map(show)));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_the_page_renders_notes_as_elements_never_as_html():
    page = (ROOT / "plugin" / "ui" / "index.html").read_text()
    block = page[page.index("// <release-notes>"):page.index("// </release-notes>")]
    md = ("Intro line\ncontinues here.\n\n- **Bold** and `code` and [a link](https://example.org/x)\n"
          "  carried on.\n- <script>alert(1)</script> [bad](javascript:alert(1))")
    out = subprocess.run(["node", "-e", NOTES_HARNESS.replace("BLOCK", block), "--", md],
                         capture_output=True, text=True, check=True).stdout
    p, ul = json.loads(out)
    assert p == "<p>Intro line continues here.</p>"
    assert "<strong>Bold</strong>" in ul and "<code>code</code>" in ul and "<a href=https://example.org/x>a link</a>" in ul
    assert "carried on." in ul
    assert "<script>alert(1)</script>" in ul and "javascript:" in ul  # only ever text: no element, no link
    assert ul.count("<a ") == 1


# ---- announcement pace set by the owner once announcements are on ----

@pytest.mark.parametrize("hour,day,limit", [(4, 12, (4, 12)), (9, 99, (4, 12)), (0, 0, (1, 1)), (None, None, (2, 6))])
def test_the_owner_sets_the_announcement_pace_within_its_bounds(tmp_path, hour, day, limit):
    s = make(tmp_path, announce=True, announce_per_hour=hour, announce_per_day=day)
    assert (s.n("announce_per_hour"), s.n("announce_per_day")) == limit


def test_a_faster_pace_announces_more_news(tmp_path, monkeypatch):
    s, spawned = news_speaker(tmp_path, monkeypatch, announce_per_hour=4)
    s.consider_news()
    assert len(spawned) == 3   # every channel that is news, up to 4 an hour


# ---- region scope: optional, empty by default (a plain flood every repeater relays) ----

from porchlight import porch as pc  # noqa: E402


class Recorder:
    token = "t"

    def __init__(self):
        self.bodies = []

    def call(self, method, path, body=None, **q):
        if path == "/api/companion/send_channel_message":
            self.bodies.append(dict(body))
            return {"sent": True}
        return {}


def scoped_porch(tmp_path, **cfg):
    p = pc.Porch(tmp_path)
    p.configure({"max_posts_per_hour": 30, **cfg}, Recorder())
    p.s.update(lit=True, port=5060)
    p.quiet_air = lambda *a, **k: None
    p.check = lambda: True
    return p


def test_posts_are_unscoped_by_default(tmp_path):
    p = scoped_porch(tmp_path)
    assert p.say("hello") and "flood_scope_key" not in p.api.bodies[0]
    assert json.loads((ROOT / "plugin" / "config.default.json").read_text())["region_scope"] == ""


@pytest.mark.parametrize("setting", ["in", "#in", " in "])
def test_a_region_scope_goes_with_every_post(tmp_path, setting):
    import hashlib
    p = scoped_porch(tmp_path, region_scope=setting)
    assert p.say("hello")
    assert p.api.bodies[0]["flood_scope_key"] == hashlib.sha256(b"#in").digest()[:16].hex()


@pytest.mark.parametrize("setting", ["", "   ", "not a region!", "x" * 40, None])
def test_an_empty_or_odd_scope_sends_a_plain_flood(tmp_path, setting):
    p = scoped_porch(tmp_path, region_scope=setting)
    assert p.say("hello") and "flood_scope_key" not in p.api.bodies[0]


# ---- the porch page's form: what Save writes and what the page shows, run in node ----

FORM_HARNESS = r"""
const els = {};
const option = (v) => ({ value: String(v) });
const field = (id, opts) => (els[id] = { id, value: "", checked: false, placeholder: "",
  options: (opts || []).map(option), append(o) { this.options.push(o); } });
global.Option = function (text, value) { return { text, value: String(value) }; };
field("p-area"); field("p-top-count");
field("p-top-hours", [24, 48, 72, 168]); field("p-max-hops", [0, 2, 4, 6, 8]); field("p-max-parts", [1, 2, 3, 4]);
field("p-ann-hour", [1, 2, 3, 4]); field("p-ann-day", [1, 2, 3, 4, 6, 8, 12]); field("p-announce"); field("p-scope");
field("p-bots");
const $ = (id) => els[id];
BLOCK
const cur = JSON.parse(process.argv[process.argv.length - 1]);
fillPorchFields(cur);
const shown = Object.fromEntries(Object.entries(els).map(([k, e]) => [k, k === "p-announce" ? e.checked : e.value]));
console.log(JSON.stringify({ shown, saved: porchFields() }));
"""


def form(cur):
    page = (ROOT / "plugin" / "ui" / "index.html").read_text()
    block = page[page.index("// <porch-form>"):page.index("// </porch-form>")]
    out = subprocess.run(["node", "-e", FORM_HARNESS.replace("BLOCK", block), "--", json.dumps(cur)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_settings_saved_by_0120_show_and_save_the_new_defaults():
    # an install updated from 0.12.0 has none of the new keys
    r = form({"area": "Springfield, IL", "top_count": 4, "top_hours": 168, "answers_saved": True})
    assert r["shown"]["p-max-hops"] == "4" and r["shown"]["p-max-parts"] == "3"
    assert r["shown"]["p-announce"] is False and r["shown"]["p-scope"] == ""
    assert (r["shown"]["p-ann-hour"], r["shown"]["p-ann-day"]) == ("2", "6")
    s = r["saved"]
    assert (s["max_reply_hops"], s["max_parts_per_answer"], s["announce"], s["region_scope"]) == (4, 3, False, "")
    assert (s["announce_per_hour"], s["announce_per_day"]) == (2, 6)


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
@pytest.mark.parametrize("hops,shown", [(5, "4"), (20, "8"), (-1, "0"), ("x", "4"), (7, "6"), (8, "8")])
def test_odd_hop_settings_show_and_save_as_an_even_step(hops, shown):
    r = form({"max_reply_hops": hops})
    assert r["shown"]["p-max-hops"] == shown and r["saved"]["max_reply_hops"] == int(shown)


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_owner_choices_round_trip_through_the_form():
    cur = {"max_reply_hops": 8, "max_parts_per_answer": 1, "announce": True, "announce_per_hour": 4,
           "announce_per_day": 12, "region_scope": "#in", "top_count": 10, "top_hours": 24}
    s = form(cur)["saved"]
    assert (s["max_reply_hops"], s["max_parts_per_answer"], s["announce"]) == (8, 1, True)
    assert (s["announce_per_hour"], s["announce_per_day"], s["region_scope"]) == (4, 12, "in")
    assert "light_request" not in s  # the form never writes a Light or Turn off request


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_out_of_range_announcement_pace_is_held_to_its_bounds():
    s = form({"announce_per_hour": 99, "announce_per_day": 0})["saved"]
    assert (s["announce_per_hour"], s["announce_per_day"]) == (4, 1)


# ---- names answers: other porches must recognise every form, or they answer the same visitor again ----

@pytest.mark.parametrize("results", [
    [{"name": "#a", "result": "named", "total": 12}],
    [{"name": "#a", "result": "known"}],
    [{"name": "#a", "result": "saved"}],
    [{"name": "#first-long-name", "result": "named", "total": 12}, {"name": "#second-long-name", "result": "named", "total": 3}],
    [{"name": "#first-long-name", "result": "saved"}, {"name": "#second-long-name", "result": "saved"},
     {"name": "#third-long-name", "result": "saved"}],
    [{"name": "#a", "result": "known"}, {"name": "#b", "result": "known"}],
    [{"name": "#a", "result": "saved"}, {"name": "#b", "result": "known"}],
])
def test_another_porch_recognises_every_names_answer(tmp_path, results):
    s = make(tmp_path)
    s.porch.area = "Rancho Santa Margarita, CA"
    who = "N" * 31
    parts = s.pack(s.results_segments(results), s.porch.budget(f"@[{who}] "), s.porch.budget(), sep="; ",
                   most=s.n("max_parts_per_answer"))
    first = f"@[{who}] {parts[0]}"
    m = sp.OTHER_ADD_RE.match(first)
    assert m and m.group(1) == who, first
    assert all(r["name"] in " ".join(parts) for r in results)  # every name answered within the cap


def test_one_name_reads_as_before_so_older_porches_recognise_it(tmp_path):
    s = make(tmp_path)
    assert s.results_segments([{"name": "#a", "result": "saved"}]) == ["#a added to Porchlight Springfield, IL"]
    assert s.results_segments([{"name": "#a", "result": "known"}]) == ["#a is already on Porchlight Springfield, IL"]


# ---- a cut answer ends cleanly ----

def test_a_cut_answer_ends_with_an_ellipsis_not_a_comma(tmp_path):
    from test_porchlight import MANY
    s = make(tmp_path, top_count=8)
    s.view_fn = lambda: MANY
    who = "N" * 31
    parts = s.pack([s.top_text(), s.newest_text(4)], s.porch.budget(f"@[{who}] "), s.porch.budget(),
                   hint=s.short_hint(), most=s.n("max_parts_per_answer"))
    assert len(parts) == 3 and parts[-1].endswith(" \u2026") and not parts[-1].rstrip(" \u2026").endswith(",")
    assert all(len(p.encode()) <= s.porch.budget() for p in parts)


def test_a_channel_heard_here_is_confirmed_in_one_post(tmp_path):
    s = make(tmp_path)
    parts = s.pack(s.results_segments([{"name": "#tornadowatch", "result": "named", "total": 23}]),
                   s.porch.budget("@[Visitor] "), s.porch.budget(), sep="; ", most=3)
    assert parts == ["#tornadowatch added to Porchlight Springfield, IL, 23 msgs here"]
    assert sp.OTHER_ADD_RE.match("@[Visitor] " + parts[0])



@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_bot_names_round_trip_through_the_form():
    r = form({"ignore_names": ["Weather Bot", "EchoBot"]})
    assert r["shown"]["p-bots"] == "Weather Bot, EchoBot"
    assert r["saved"]["ignore_names"] == ["Weather Bot", "EchoBot"]
    assert form({})["saved"]["ignore_names"] == []


def test_bot_names_typed_on_the_page_are_cleaned():
    page = (ROOT / "plugin" / "ui" / "index.html").read_text()
    block = page[page.index("// <porch-form>"):page.index("// </porch-form>")]
    js = FORM_HARNESS.replace("BLOCK", block).replace(
        "fillPorchFields(cur);", "fillPorchFields(cur); els['p-bots'].value = ' Weather Bot ,, echobot, EchoBot, ' ;")
    if not shutil.which("node"):
        pytest.skip("node not installed")
    out = json.loads(subprocess.run(["node", "-e", js, "--", "{}"], capture_output=True, text=True, check=True).stdout)
    assert out["saved"]["ignore_names"] == ["Weather Bot", "EchoBot"]  # trimmed, no blanks, one per name (any case)
