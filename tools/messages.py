"""Every message Porchlight can send, rendered by the plugin's own code: python tools/messages.py > docs/MESSAGES.md

Each kind is shown twice: with typical data (what people usually see) and with the longest data the code allows
(31-character sender, 31-character channel names, the longest area, the most channels), under the default settings
and the owner's most. tests/test_packaging.py checks the file in the repository is current."""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from porchlight import __version__  # noqa: E402
from porchlight import porch as pc  # noqa: E402
from porchlight import speaker as sp  # noqa: E402
from porchlight.core import Store  # noqa: E402

NOW = 1_800_000_000.0  # a fixed clock, so the file only changes when the code does
DAY = sp.DAY
WHO = "Visitor"
LONG_WHO = "N" * 31                      # MeshCore node names are at most 31 bytes
LONG_AREA = "Rancho Santa Margarita, CA"
L = lambda i: "#" + f"x{i:02d}" + "a" * 28  # noqa: E731  31 characters after '#', the longest a name can be


class Porch:
    lit, area = True, "Springfield, IL"

    def budget(self, tag=""):
        return pc.PACKET_TEXT - len(pc.NODE_NAME) - 2 - len(tag.encode())


def chan(name, n, kind="hashtag", found=None, people=6):
    msgs = [{"t": NOW - 600 - i * 60, "sender": f"p{i % people}", "text": "x"} for i in range(n)]
    return {"key": name, "name": name, "kind": kind, "found_at": found, "last": NOW - 600, "msgs": msgs}


TYPICAL = {"channels": [chan("#test", 100), chan("#meshnet", 34), chan("#echo", 12), chan("#wx", 5),
                        chan("#wardriving", 40), chan("#noise", 3, "discovered", NOW - DAY)],
           "regions": {"window_days": 3, "top": [{"name": "in", "count": 412}, {"name": "in-ind", "count": 96}],
                       "unknown": 7, "new_heard": [{"name": "in-laf", "first": NOW - DAY}]}}
LONGEST = {"channels": [chan(L(i), 100) for i in range(12)]
           + [chan("#wardriving", 40)]
           + [chan(L(50 + i), 3, "discovered", NOW - DAY - i) for i in range(4)],
           "regions": {"window_days": 3, "top": [{"name": "r" * 30 + str(i), "count": 99999} for i in range(5)],
                       "unknown": 99999, "new_heard": [{"name": "n" * 30 + str(i), "first": NOW - DAY} for i in range(6)]}}


def speaker(view, area, **cfg):
    s = sp.Speaker(Path(tempfile.mkdtemp()), Porch(), Store(), lambda: view)
    s.configure({"auto_channels": ["#wardriving"], **cfg})
    s.porch.area = area
    return s


def answer(s, kind, who, greeted=True):
    """The posts _answer would send, built the same way."""
    if kind == "help":
        segs, hint, sep = s.help_segments(), "", " "
    elif kind == "regions":
        segs, hint, sep = s.region_segments() or [s.no_regions_text()], s.short_hint(), sp.SEP
    else:
        newest = s.newest_text(int(s.c("newest_count", 4)))
        if not greeted:
            segs, hint = [s.welcome_text(), newest], s.welcome_hint()
        else:
            top = s.top_text() or f"No hashtag channel traffic heard here in {s.span()}."
            segs, hint = [top, newest] + s.region_segments(new=False), s.short_hint()
        sep = sp.SEP
    parts = s.pack(segs, s.porch.budget(f"@[{who}] "), s.porch.budget(), hint=hint, sep=sep,
                   most=s.n("max_parts_per_answer"))
    return [f"@[{who}] {p}" if i == 0 else p for i, p in enumerate(parts)]


def names(s, results, who):
    parts = s.pack(s.results_segments(results), s.porch.budget(f"@[{who}] "), s.porch.budget(), sep="; ",
                   most=s.n("max_parts_per_answer"))
    return [f"@[{who}] {p}" if i == 0 else p for i, p in enumerate(parts)]


def region_names(s, results, who):
    parts = s.pack(s.region_results_segments(results), s.porch.budget(f"@[{who}] "), s.porch.budget(), sep="; ",
                   most=s.n("max_parts_per_answer"))
    return [f"@[{who}] {p}" if i == 0 else p for i, p in enumerate(parts)]


def on_air(text):
    """What goes on air: '<node name>: <text>' in a GRP_TXT packet (channel hash, MAC, AES blocks)."""
    shown = f"{pc.NODE_NAME}: {text}"
    plain = 5 + len(shown.encode())
    return len(shown.encode()), 3 + -(-plain // 16) * 16


def block(posts):
    out = ["```"]
    out += [f"{pc.NODE_NAME}: {p}" for p in posts]
    out.append("```")
    sizes = [on_air(p) for p in posts]
    out.append(f"{len(posts)} post{'s' if len(posts) != 1 else ''}; text "
               + ", ".join(f"{t} B" for t, _ in sizes) + f" (limit {pc.PACKET_TEXT} B); encrypted payload "
               + ", ".join(f"{a} B" for _, a in sizes) + ".")
    return out


def main() -> None:
    old = time.time
    time.time = lambda: NOW  # every window and "new" check uses the fixed clock
    try:
        sys.stdout.write(render())
    finally:
        time.time = old


def render() -> str:
    t = speaker(TYPICAL, "Springfield, IL")
    w3 = speaker(LONGEST, LONG_AREA, top_count=10)
    w4 = speaker(LONGEST, LONG_AREA, top_count=10, max_parts_per_answer=4)
    worst = lambda f: (f(w3), f(w4))  # noqa: E731
    r = []
    add = r.append
    add(f"# Every message Porchlight sends ({__version__})")
    add("")
    add("Generated from the plugin's own code by `tools/messages.py`; do not edit by hand. Porchlight posts only in "
        "`#porchlight`, through its own companion, and nowhere else. Three things can make it post: an answer to someone "
        "who asked in `#porchlight`, one part of an earlier answer that person asks for again, and (only if the owner "
        "turns them on) an announcement of a channel that just became active. It listens at any distance (channels, "
        "names and region names people send in are recorded however far away they were heard) but answers only people "
        "within its hop limit.")
    add("")
    add("## Limits that apply to every post")
    add("")
    add("| Limit | Default | Owner can set | Where |")
    add("| --- | --- | --- | --- |")
    add(f"| Posts per hour, all kinds together | {30} | `max_posts_per_hour` | survives a restart |")
    add("| Posts per answer | 3 | 1 to 4 | longer answers are cut at the end, least busy channels first |")
    add("| Answer only people within | 4 hops | 0, 2, 4, 6 or 8 | farther or unknown: heard and recorded, no answer |")
    add("| Same ask from the same person | once a minute | no | |")
    add("| Names and region names sent in by one person | 10 an hour | no | |")
    add("| Announcements | off | on/off; 1 to 4 an hour (2), 1 to 12 a day (6) | inside the 30 an hour |")
    add("| Region scope | none (plain flood) | a region name | optional |")
    add("| Retries | none | no | a post that fails is not sent again |")
    add("")
    add(f"A post is at most {pc.PACKET_TEXT} bytes of text including the node name (`{pc.NODE_NAME}: `), so at most "
        f"{pc.PACKET_TEXT - len(pc.NODE_NAME) - 2} bytes of message; that is one MeshCore channel message "
        "(GRP_TXT), encrypted payload at most 99 bytes. Several porches can hear the same ask: the nearest answers first "
        "and the others hear it and stay quiet, so one ask gets one answer. Porches never answer each other.")
    add("")

    add("## 1. Welcome: the first knock from someone")
    add("")
    add("**Trigger:** a message in `#porchlight` that is just `porchlight`, `#porchlight`, `porch light` or `knock` "
        "(`knock knock`), from someone this porch has not welcomed in 180 days.")
    add("")
    add("Typical:")
    r += block(answer(t, "knock", WHO, greeted=False))
    add("")
    a, b = worst(lambda s: answer(s, "knock", LONG_WHO, greeted=False))
    add("Longest (31-character sender and channel names, long area, 10 channels), default cap:")
    r += block(a)
    add("")
    add("Same, owner's most (4 posts):")
    r += block(b)
    add("")

    add("## 2. Busiest channels: later knocks")
    add("")
    add("**Trigger:** the same knock words from someone already welcomed. Counts are people's posts in the window "
        "(default 7 days); posts by bots and porches don't count; `100+` means all of the last 100 kept are people's.")
    add("")
    add("Typical:")
    r += block(answer(t, "knock", WHO))
    add("")
    a, b = worst(lambda s: answer(s, "knock", LONG_WHO))
    add("Longest, default cap:")
    r += block(a)
    add("")
    add("Same, owner's most (4 posts):")
    r += block(b)
    add("")
    add("When no hashtag channel was heard:")
    r += block(answer(speaker({"channels": []}, "Springfield, IL"), "knock", WHO))
    add("")

    add("## 3. Help")
    add("")
    add("**Trigger:** `help` (also `!help`, `/help`) or `porchlight help`.")
    add("")
    r += block(answer(t, "help", WHO))
    add("")
    add("Longest:")
    r += block(answer(w3, "help", LONG_WHO))
    add("")

    add("## 4. Region scopes heard")
    add("")
    add("**Trigger:** `porchlight regions` (or `scopes`), or a message in `#porchlight` that mentions regions or scopes; "
        "at most one such answer every 2 minutes from this porch.")
    add("")
    r += block(answer(t, "regions", WHO))
    add("")
    a, b = worst(lambda s: answer(s, "regions", LONG_WHO))
    add("Longest, default cap:")
    r += block(a)
    add("")
    add("When none was heard:")
    r += block(answer(speaker({"channels": [], "regions": {"window_days": 3, "top": [], "unknown": 0}},
                              "Springfield, IL"), "regions", WHO))
    add("")

    add("## 5. Names sent in")
    add("")
    add("**Trigger:** a message that is only one to three `#names`, or `porchlight add #name ...`. A porch that heard "
        "traffic on the channel answers; if none did, the nearest confirms the name was added after 75 seconds.")
    add("")
    for label, res in (("Heard here", [{"name": "#tornadowatch", "result": "named", "total": 23}]),
                       ("Already known", [{"name": "#meshnet", "result": "known"}]),
                       ("Not heard here yet", [{"name": "#newtown", "result": "saved"}]),
                       ("Three at once", [{"name": "#a-channel", "result": "saved"}, {"name": "#b-channel", "result": "saved"},
                                          {"name": "#meshnet", "result": "known"}])):
        add(f"{label}:")
        r += block(names(t, res, WHO))
        add("")
    longest = [{"name": L(i), "result": "named", "total": 99999} for i in range(3)]
    add("Longest (three 31-character names, all heard here, 31-character sender, long area), default cap:")
    r += block(names(w3, longest, LONG_WHO))
    add("")

    add("## 6. Region names sent in")
    add("")
    add("**Trigger:** `porchlight region <name>` or `porchlight scope <name>` (up to three names). Every porch that hears "
        "it, at any distance, tests the name against the scoped packets it kept and remembers it; only one within its "
        "hop limit answers. A porch that heard the region's traffic answers; if none did, the nearest confirms after 75 "
        "seconds. The plural (`porchlight regions`) asks for the list instead.")
    add("")
    for label, res in (("Matched traffic heard here", [{"name": "in-ind", "result": "matched", "count": 37}]),
                       ("Carried or known, heard lately", [{"name": "in", "result": "carried", "count": 412}]),
                       ("Known, quiet lately", [{"name": "in", "result": "carried", "count": 0}]),
                       ("Not heard here yet", [{"name": "in-laf", "result": "noted", "count": 0}])):
        add(f"{label}:")
        r += block(region_names(t, res, WHO))
        add("")
    add("Longest (three 30-character names, 31-character sender), default cap:")
    r += block(region_names(w3, [{"name": "r" * 29 + str(i), "result": "matched", "count": 99999} for i in range(3)],
                            LONG_WHO))
    add("")

    add("## 7. One part again")
    add("")
    add("**Trigger:** `porchlight 2 of 3` (or `2/3`) from the person a multi-part answer was for, within an hour. "
        "One post: the part as it was, with `@[who]` when it fits.")
    add("")
    parts = answer(t, "knock", WHO)
    if len(parts) > 1:
        r += block([f"@[{WHO}] {parts[1]}"])
    add("")

    add("## 8. Announcements (off unless the owner turns them on)")
    add("")
    add("**Trigger:** none from people. With announcements on, a hashtag channel heard for the first time, or again "
        "after 7 quiet days, is announced once, after a random 10 to 90 second wait, and not at all if another porch "
        "announced it first. Nothing is announced in the first 30 minutes after install.")
    add("")
    r += block([t.announce_text("#tornadowatch", ("first", 0))])
    r += block([t.announce_text("#tornadowatch", ("back", 9))])
    add("")
    add("Longest:")
    r += block([w3.announce_text(L(1), ("back", 9))])
    add("")
    return "\n".join(r) + "\n"


if __name__ == "__main__":
    main()
