"""0.12.1: the catalogue review of 0.12.0 (a late Save relit the porch; bot posts decided 100+) and the catalogue's
airtime safeguards (a reply hop limit, an announcement cap with an owner switch)."""
import threading
import time
from types import SimpleNamespace

import pytest

from porchlight import main as pm
from porchlight import speaker as sp
from porchlight.core import Store

from test_porchlight import FakePorch, hear
from test_0120 import make, news_speaker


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


# ---- safeguard: answer only knocks from within max_reply_hops (default 4, owners may set 0 to 8) ----

@pytest.mark.parametrize("hops,answered", [(0, True), (1, True), (4, True), (5, False), (None, False)])
def test_knocks_are_answered_within_4_hops_by_default(tmp_path, hops, answered):
    s = make(tmp_path)
    assert bool(hear(s, "Visitor", "porchlight", hops=hops)) is answered


def test_a_direct_knock_is_answered_at_zero_hops(tmp_path):
    s = make(tmp_path, max_reply_hops=0)
    assert hear(s, "Neighbour", "porchlight", hops=0)
    assert not hear(s, "Further", "porchlight", hops=1)


@pytest.mark.parametrize("setting,limit", [(8, 8), (20, 8), (2, 2), (-3, 0), ("x", 4)])
def test_the_owner_can_raise_the_limit_to_8_but_not_beyond(tmp_path, setting, limit):
    s = make(tmp_path, max_reply_hops=setting)
    assert s.n("max_reply_hops") == limit


def test_8_hops_is_answered_when_the_owner_allows_it(tmp_path):
    s = make(tmp_path, max_reply_hops=8)
    assert hear(s, "Downtown", "porchlight", hops=8)
    assert not hear(s, "Further", "porchlight", hops=9)


def test_names_sent_from_too_far_get_no_answer(tmp_path):
    s = make(tmp_path)
    assert not hear(s, "Far", "#tornadowatch", hops=6)


# ---- safeguard: announcements have their own cap (2 an hour, 6 a day) and an owner switch ----

def test_announcements_are_capped_at_2_an_hour_by_default(tmp_path, monkeypatch):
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
    s = make(tmp_path, announce_delay_min=0, announce_delay_max=0)
    s.porch = AnnouncingPorch()
    s.pending.add("#tornadowatch")
    s._announce("#tornadowatch", time.time())
    assert s.porch.said and len(s.st["ann_sent"]) == 1
    again = sp.Speaker(tmp_path, FakePorch(), Store(), lambda: {})
    again.configure({})
    assert again.announce_left() == 1  # 2 an hour, 1 used


def test_an_announcement_waiting_its_turn_is_dropped_once_the_cap_is_used(tmp_path):
    s = make(tmp_path, announce_delay_min=0, announce_delay_max=0)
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
