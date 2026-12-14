"""Region scopes heard by this repeater: which region each scoped flood belongs to, for `porchlight regions`.

A scoped packet (route TRANSPORT_FLOOD 0 / TRANSPORT_DIRECT 3) carries a 16-bit transport code =
HMAC-SHA256(region key, payload type byte + payload)[:2] (MeshCore TransportKey::calcTransportCode; 0000/FFFF reserved).
The region key is sha256("#name")[:16], the same key openHop stores, so the regions this repeater carries can be matched.
openHop's packet list leaves out the raw bytes, so each new scoped packet is looked up once by hash and cached in
data/regions.json. Only packets heard on air count (rssi != 0); our own transmissions don't.

Unknown regions: a scoped packet that matches none of our regions is KEPT
(transport code, payload type, payload, signal, path) for a year in regions.json `unknown`, so it can be tested later
against names a group publishes. Nothing is guessed here.

Suggested regions (0.13.0): people post `porchlight region <name>` in #porchlight. Every porch that hears it tests the
name against the scoped packets it kept and remembers it (regions.json `learned`), matched or not, so packets heard
later are named too. Each mesh learns the scopes really in use from its own people; there is no central list.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
import threading
import time
import urllib.parse
import urllib.request

log = logging.getLogger("porchlight")
SCOPED_ROUTES = (0, 3)
UNKNOWN = "?"
KEEP_UNKNOWN_S = 365 * 86400
MAX_UNKNOWN = 500
MAX_LEARNED = 200
REGION_NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,30}$")


def region_key(name: str) -> bytes:
    """A region's key: sha256("#name")[:16], as openHop and MeshCore derive it."""
    return hashlib.sha256(("#" + name).encode()).digest()[:16]


def clean_region(name) -> str | None:
    name = str(name or "").strip().strip(".,!?;:()[]'\"").lstrip("#")
    return name if REGION_NAME_RE.match(name) else None


def transport_code(key: bytes, ptype: int, payload: bytes) -> int:
    v = int.from_bytes(hmac.new(key, bytes([ptype]) + payload, hashlib.sha256).digest()[:2], "little")
    return 1 if v == 0 else (0xFFFE if v == 0xFFFF else v)


class Regions:
    def __init__(self, path, window_days: float = 3.0):
        self.path = path
        self.window = window_days * 86400
        self.hits: dict = {}  # packet_hash -> [t, region name or "?"]
        self.keys: list = []  # [{name, created_at}] carried by this repeater
        self.dirty = False
        self.last_run = 0.0
        self.unknown: dict = {}  # packet_hash -> {t, code, type, payload, rssi, snr, path} (kept a year)
        self.first_heard: dict = {}  # region name -> when we first heard it on air (kept for good)
        self.learned: dict = {}  # region name people suggested -> {added, matched}; its key is region_key(name)
        self.lock = threading.RLock()  # suggestions (speaker) and refreshes (main loop) both change the state
        try:
            d = json.loads(path.read_text())
            self.hits, self.unknown = d.get("hits", {}), d.get("unknown", {})
            self.first_heard = d.get("first_heard", {})
            self.learned = d.get("learned", {})
        except (OSError, ValueError):
            self.hits = {}
        for t, n in self.hits.values():  # seed from hits cached before 0.6.5
            if n != UNKNOWN and t < self.first_heard.get(n, float("inf")):
                self.first_heard[n] = t
        # Unknown hits from before 0.6.2 were counted without their details: look them up again.
        for h in [h for h, (_, n) in self.hits.items() if n == UNKNOWN and h not in self.unknown]:
            del self.hits[h]

    def _get(self, base: str, token: str, path: str, **q):
        url = f"{base}{path}" + ("?" + urllib.parse.urlencode(q) if q else "")
        with urllib.request.urlopen(urllib.request.Request(url, headers={"X-API-Key": token}), timeout=20) as r:
            body = json.load(r)
        if not body.get("success", True):
            raise RuntimeError(body.get("error", "API error"))
        return body.get("data")

    def update(self, base: str, token: str, every_s: float = 300) -> bool:
        """Refresh at most every every_s; returns True when the view changed."""
        now = time.time()
        if now - self.last_run < every_s:
            return False
        self.last_run = now
        keys = self._get(base, token, "/api/transport_keys") or []
        self.keys = [{"name": (k.get("name") or "").lstrip("#"), "created_at": k.get("created_at") or 0,
                      "key": base64.b64decode(k["transport_key"])} for k in keys if k.get("transport_key")]
        carried = {k["name"].lower() for k in self.keys}
        with self.lock:  # a suggested name this repeater now carries needs no learning
            dropped = [n for n in self.learned if n.lower() in carried]
            for n in dropped:
                del self.learned[n]
        start = now - self.window
        recs = []
        for route in SCOPED_ROUTES:
            recs += self._get(base, token, "/api/filtered_packets", route=route,
                              start_timestamp=f"{start:.3f}", limit=1000) or []
        changed = bool(dropped)
        for rec in recs:
            h = rec.get("packet_hash")
            if not h or h in self.hits or not rec.get("rssi"):
                continue
            try:
                full = self._get(base, token, "/api/packet_by_hash", packet_hash=h)
                full = full[0] if isinstance(full, list) else full
                raw = bytes.fromhex(full["raw_packet"])
                code = raw[1] | raw[2] << 8
                payload = bytes.fromhex(full["payload"])
                ptype = int(full["type"])
            except Exception as e:  # keep going; try this one again next time
                log.warning("region lookup %s failed: %s", h, e)
                continue
            name = next((k["name"] for k in self._all_keys() if transport_code(k["key"], ptype, payload) == code), UNKNOWN)
            t = rec.get("timestamp") or now
            self.hits[h] = [t, name]
            if name != UNKNOWN and t < self.first_heard.get(name, float("inf")):
                self.first_heard[name] = t
            if name == UNKNOWN:
                self.unknown[h] = {"t": t, "code": f"{code:04x}", "type": ptype, "payload": full["payload"],
                                   "rssi": full.get("rssi"), "snr": full.get("snr"), "path": full.get("original_path")}
                log.info("unknown region: packet %s code %04x type %d", h, code, ptype)
            changed = True
        for h in [h for h, (t, _) in self.hits.items() if t < start]:
            del self.hits[h]
            changed = True
        old = sorted((u["t"], h) for h, u in self.unknown.items())
        for t, h in old[:max(0, len(old) - MAX_UNKNOWN)] + [x for x in old if x[0] < now - KEEP_UNKNOWN_S]:
            if self.unknown.pop(h, None) is not None:
                changed = True
        if changed:
            self._save()
        self.dirty = True
        return True

    def _save(self) -> None:
        with self.lock:
            data = {"hits": self.hits, "unknown": self.unknown, "first_heard": self.first_heard, "learned": self.learned}
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, separators=(",", ":")))
            tmp.replace(self.path)

    def _all_keys(self) -> list:
        """Regions this repeater carries, then regions people suggested here."""
        carried = {k["name"] for k in self.keys}
        return self.keys + [{"name": n, "key": region_key(n)} for n in self.learned if n not in carried]

    def count(self, name: str) -> int:
        """Scoped packets of this region heard in the window."""
        return sum(1 for _, n in self.hits.values() if n == name)

    def suggest(self, raw, now: float | None = None) -> dict | None:
        """A region name someone posted (`porchlight region <name>`): test it against the scoped packets kept here and
        remember it. result: carried (this repeater carries it), known (suggested here before), matched (named
        traffic heard here just now), noted (none of its traffic heard here yet). None for something that isn't a
        region name."""
        name = clean_region(raw)
        if not name:
            return None
        now = time.time() if now is None else now
        with self.lock:
            for k in self.keys:
                if k["name"].lower() == name.lower():
                    return {"name": k["name"], "result": "carried", "count": self.count(k["name"])}
            for n in self.learned:
                if n.lower() == name.lower():
                    return {"name": n, "result": "known", "count": self.count(n)}
            # MeshCore region names are usually lower case; try the name as written, then in lower case
            for cand in dict.fromkeys([name, name.lower()]):
                key = region_key(cand)
                found = [h for h, u in self.unknown.items()
                         if transport_code(key, int(u["type"]), bytes.fromhex(u["payload"])) == int(u["code"], 16)]
                if found:
                    for h in found:
                        u = self.unknown.pop(h)
                        if h in self.hits:
                            self.hits[h] = [self.hits[h][0], cand]
                        if u["t"] < self.first_heard.get(cand, float("inf")):
                            self.first_heard[cand] = u["t"]
                    self.learned[cand] = {"added": now, "matched": len(found)}
                    self._trim()
                    self._save()
                    self.dirty = True
                    return {"name": cand, "result": "matched", "count": len(found)}
            self.learned[name] = {"added": now, "matched": 0}
            self._trim()
            self._save()
            self.dirty = True
            return {"name": name, "result": "noted", "count": 0}

    def _trim(self) -> None:
        """At most MAX_LEARNED names: the oldest that never matched anything go first."""
        if len(self.learned) <= MAX_LEARNED:
            return
        for n, _ in sorted(self.learned.items(), key=lambda kv: (kv[1].get("matched", 0) > 0, kv[1].get("added", 0))):
            if len(self.learned) <= MAX_LEARNED:
                break
            del self.learned[n]

    def view(self) -> dict:
        counts: dict = {}
        for _, name in self.hits.values():
            counts[name] = counts.get(name, 0) + 1
        unknown = counts.pop(UNKNOWN, 0)
        top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        newest = sorted(self.keys, key=lambda k: -k["created_at"])
        return {"window_days": round(self.window / 86400, 1), "updated": self.last_run,
                "top": [{"name": n, "count": c} for n, c in top], "unknown": unknown,
                "carried": len(self.keys), "unknown_kept": len(self.unknown),
                "learned": [{"name": n, "added": v.get("added"), "matched": v.get("matched", 0)}
                            for n, v in sorted(self.learned.items(), key=lambda kv: -(kv[1].get("added") or 0))],
                "newest": [{"name": k["name"], "added": k["created_at"]} for k in newest[:200]],
                # "New regions" = regions first heard on air lately, newest first
                "new_heard": [{"name": n, "first": t} for n, t in sorted(self.first_heard.items(), key=lambda kv: -kv[1])][:50]}
