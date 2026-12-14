# Every message Porchlight sends (0.13.0)

Generated from the plugin's own code by `tools/messages.py`; do not edit by hand. Porchlight posts only in `#porchlight`, through its own companion, and nowhere else. Three things can make it post: an answer to someone who asked in `#porchlight`, one part of an earlier answer that person asks for again, and (only if the owner turns them on) an announcement of a channel that just became active. It listens at any distance (channels, names and region names people send in are recorded however far away they were heard) but answers only people within its hop limit.

## Limits that apply to every post

| Limit | Default | Owner can set | Where |
| --- | --- | --- | --- |
| Posts per hour, all kinds together | 30 | `max_posts_per_hour` | survives a restart |
| Posts per answer | 3 | 1 to 4 | longer answers are cut at the end, least busy channels first |
| Answer only people within | 4 hops | 0, 2, 4, 6 or 8 | farther or unknown: heard and recorded, no answer |
| Same ask from the same person | once a minute | no | |
| Names and region names sent in by one person | 10 an hour | no | |
| Announcements | off | on/off; 1 to 4 an hour (2), 1 to 12 a day (6) | inside the 30 an hour |
| Region scope | none (plain flood) | a region name | optional |
| Retries | none | no | a post that fails is not sent again |

A post is at most 91 bytes of text including the node name (`Porchlight: `), so at most 79 bytes of message; that is one MeshCore channel message (GRP_TXT), encrypted payload at most 99 bytes. Several porches can hear the same ask: the nearest answers first and the others hear it and stay quiet, so one ask gets one answer. Porches never answer each other.

## 1. Welcome: the first knock from someone

**Trigger:** a message in `#porchlight` that is just `porchlight`, `#porchlight`, `porch light` or `knock` (`knock knock`), from someone this porch has not welcomed in 180 days.

Typical:
```
Porchlight: @[Visitor] 1/2 Welcome! Active near Springfield, IL: #test, #meshnet, #echo
Porchlight: 2/2 #wx, #wardriving (bots) | New in 3 days: #noise
```
2 posts; text 87 B, 63 B (limit 91 B); encrypted payload 99 B, 83 B.

Longest (31-character sender and channel names, long area, 10 channels), default cap:
```
Porchlight: @[NNNNNNNNNNNNNNNNNNNNNNNNNNNNNNN] 1/3 Welcome! Active near Rancho Santa
Porchlight: 2/3 Margarita, CA: #x00aaaaaaaaaaaaaaaaaaaaaaaaaaaa,
Porchlight: 3/3 #x01aaaaaaaaaaaaaaaaaaaaaaaaaaaa, #x02aaaaaaaaaaaaaaaaaaaaaaaaaaaa …
```
3 posts; text 84 B, 64 B, 86 B (limit 91 B); encrypted payload 99 B, 83 B, 99 B.

Same, owner's most (4 posts):
```
Porchlight: @[NNNNNNNNNNNNNNNNNNNNNNNNNNNNNNN] 1/4 Welcome! Active near Rancho Santa
Porchlight: 2/4 Margarita, CA: #x00aaaaaaaaaaaaaaaaaaaaaaaaaaaa,
Porchlight: 3/4 #x01aaaaaaaaaaaaaaaaaaaaaaaaaaaa, #x02aaaaaaaaaaaaaaaaaaaaaaaaaaaa,
Porchlight: 4/4 #x03aaaaaaaaaaaaaaaaaaaaaaaaaaaa, #x04aaaaaaaaaaaaaaaaaaaaaaaaaaaa …
```
4 posts; text 84 B, 64 B, 83 B, 86 B (limit 91 B); encrypted payload 99 B, 83 B, 99 B, 99 B.

## 2. Busiest channels: later knocks

**Trigger:** the same knock words from someone already welcomed. Counts are people's posts in the window (default 7 days); posts by bots and porches don't count; `100+` means all of the last 100 kept are people's.

Typical:
```
Porchlight: @[Visitor] 1/3 Busiest, 7 days: #test 100+, #meshnet 34, #echo 12, #wx 5
Porchlight: 2/3 #wardriving (bots) | New in 3 days: #noise
Porchlight: 3/3 Top regions 72h: in 412, in-ind 96 (+7 unknown)
```
3 posts; text 84 B, 58 B, 63 B (limit 91 B); encrypted payload 99 B, 67 B, 83 B.

Longest, default cap:
```
Porchlight: @[NNNNNNNNNNNNNNNNNNNNNNNNNNNNNNN] 1/3 Busiest, 7 days
Porchlight: 2/3 #x00aaaaaaaaaaaaaaaaaaaaaaaaaaaa 100+
Porchlight: 3/3 #x01aaaaaaaaaaaaaaaaaaaaaaaaaaaa 100+ …
```
3 posts; text 66 B, 53 B, 57 B (limit 91 B); encrypted payload 83 B, 67 B, 67 B.

Same, owner's most (4 posts):
```
Porchlight: @[NNNNNNNNNNNNNNNNNNNNNNNNNNNNNNN] 1/4 Busiest, 7 days
Porchlight: 2/4 #x00aaaaaaaaaaaaaaaaaaaaaaaaaaaa 100+
Porchlight: 3/4 #x01aaaaaaaaaaaaaaaaaaaaaaaaaaaa 100+
Porchlight: 4/4 #x02aaaaaaaaaaaaaaaaaaaaaaaaaaaa 100+ …
```
4 posts; text 66 B, 53 B, 53 B, 57 B (limit 91 B); encrypted payload 83 B, 67 B, 67 B, 67 B.

When no hashtag channel was heard:
```
Porchlight: @[Visitor] No hashtag channel traffic heard here in 7 days.
```
1 post; text 71 B (limit 91 B); encrypted payload 83 B.

## 3. Help

**Trigger:** `help` (also `!help`, `/help`) or `porchlight help`.

```
Porchlight: @[Visitor] 1/3 Porchlight shows busy channels near Springfield, IL.
Porchlight: 2/3 Send porchlight or knock to list them. Post #name to add one
Porchlight: 3/3 Scopes: porchlight regions, or porchlight region <name> to add
```
3 posts; text 79 B, 76 B, 78 B (limit 91 B); encrypted payload 99 B, 99 B, 99 B.

Longest:
```
Porchlight: @[NNNNNNNNNNNNNNNNNNNNNNNNNNNNNNN] 1/3 Porchlight shows busy channels near
Porchlight: 2/3 Rancho Santa Margarita, CA.
Porchlight: 3/3 Send porchlight or knock to list them. Post #name to add one …
```
3 posts; text 86 B, 43 B, 80 B (limit 91 B); encrypted payload 99 B, 51 B, 99 B.

## 4. Region scopes heard

**Trigger:** `porchlight regions` (or `scopes`), or a message in `#porchlight` that mentions regions or scopes; at most one such answer every 2 minutes from this porch.

```
Porchlight: @[Visitor] 1/2 Top regions 72h: in 412, in-ind 96 (+7 unknown)
Porchlight: 2/2 New regions: in-laf | Know a channel? Post #name here
```
2 posts; text 74 B, 69 B (limit 91 B); encrypted payload 83 B, 83 B.

Longest, default cap:
```
Porchlight: @[NNNNNNNNNNNNNNNNNNNNNNNNNNNNNNN] 1/3 Top regions 72h
Porchlight: 2/3 rrrrrrrrrrrrrrrrrrrrrrrrrrrrrr0 99999
Porchlight: 3/3 rrrrrrrrrrrrrrrrrrrrrrrrrrrrrr1 99999 …
```
3 posts; text 66 B, 53 B, 57 B (limit 91 B); encrypted payload 83 B, 67 B, 67 B.

When none was heard:
```
Porchlight: @[Visitor] No region-scoped traffic heard here in 72h
```
1 post; text 65 B (limit 91 B); encrypted payload 83 B.

## 5. Names sent in

**Trigger:** a message that is only one to three `#names`, or `porchlight add #name ...`. A porch that heard traffic on the channel answers; if none did, the nearest confirms the name was added after 75 seconds.

Heard here:
```
Porchlight: @[Visitor] #tornadowatch added to Porchlight Springfield, IL, 23 msgs here
```
1 post; text 86 B (limit 91 B); encrypted payload 99 B.

Already known:
```
Porchlight: @[Visitor] #meshnet is already on Porchlight Springfield, IL
```
1 post; text 72 B (limit 91 B); encrypted payload 83 B.

Not heard here yet:
```
Porchlight: @[Visitor] #newtown added to Porchlight Springfield, IL
```
1 post; text 67 B (limit 91 B); encrypted payload 83 B.

Three at once:
```
Porchlight: @[Visitor] 1/2 #meshnet is already on Porchlight Springfield, IL
Porchlight: 2/2 Added to Porchlight Springfield, IL: #a-channel, #b-channel
```
2 posts; text 76 B, 75 B (limit 91 B); encrypted payload 99 B, 83 B.

Longest (three 31-character names, all heard here, 31-character sender, long area), default cap:
```
Porchlight: @[NNNNNNNNNNNNNNNNNNNNNNNNNNNNNNN] 1/3 Added to Porchlight Rancho Santa
Porchlight: 2/3 Margarita, CA: #x00aaaaaaaaaaaaaaaaaaaaaaaaaaaa (99999 msgs here),
Porchlight: 3/3 #x01aaaaaaaaaaaaaaaaaaaaaaaaaaaa (99999 msgs here) …
```
3 posts; text 83 B, 82 B, 70 B (limit 91 B); encrypted payload 99 B, 99 B, 83 B.

## 6. Region names sent in

**Trigger:** `porchlight region <name>` or `porchlight scope <name>` (up to three names). Every porch that hears it, at any distance, tests the name against the scoped packets it kept and remembers it; only one within its hop limit answers. A porch that heard the region's traffic answers; if none did, the nearest confirms after 75 seconds. The plural (`porchlight regions`) asks for the list instead.

Matched traffic heard here:
```
Porchlight: @[Visitor] Region in-ind learned: 37 scoped packets heard here
```
1 post; text 74 B (limit 91 B); encrypted payload 83 B.

Carried or known, heard lately:
```
Porchlight: @[Visitor] Region in: 412 scoped packets heard here in 72h
```
1 post; text 70 B (limit 91 B); encrypted payload 83 B.

Known, quiet lately:
```
Porchlight: @[Visitor] Region in known here, none heard in 72h
```
1 post; text 62 B (limit 91 B); encrypted payload 83 B.

Not heard here yet:
```
Porchlight: @[Visitor] Region in-laf noted, none heard here yet
```
1 post; text 63 B (limit 91 B); encrypted payload 83 B.

Longest (three 30-character names, 31-character sender), default cap:
```
Porchlight: @[NNNNNNNNNNNNNNNNNNNNNNNNNNNNNNN] 1/3 Region rrrrrrrrrrrrrrrrrrrrrrrrrrrrr0
Porchlight: 2/3 learned: 99999 scoped packets heard here
Porchlight: 3/3 Region rrrrrrrrrrrrrrrrrrrrrrrrrrrrr1 learned: 99999 scoped packets heard
```
3 posts; text 88 B, 56 B, 89 B (limit 91 B); encrypted payload 99 B, 67 B, 99 B.

## 7. One part again

**Trigger:** `porchlight 2 of 3` (or `2/3`) from the person a multi-part answer was for, within an hour. One post: the part as it was, with `@[who]` when it fits.

```
Porchlight: @[Visitor] 2/3 #wardriving (bots) | New in 3 days: #noise
```
1 post; text 69 B (limit 91 B); encrypted payload 83 B.

## 8. Announcements (off unless the owner turns them on)

**Trigger:** none from people. With announcements on, a hashtag channel heard for the first time, or again after 7 quiet days, is announced once, after a random 10 to 90 second wait, and not at all if another porch announced it first. Nothing is announced in the first 30 minutes after install.

```
Porchlight: #tornadowatch (heard for the first time near Springfield, IL)
```
1 post; text 73 B (limit 91 B); encrypted payload 83 B.
```
Porchlight: #tornadowatch (heard again near Springfield, IL after 9 days)
```
1 post; text 73 B (limit 91 B); encrypted payload 83 B.

Longest:
```
Porchlight: #x01aaaaaaaaaaaaaaaaaaaaaaaaaaaa (Rancho Santa Margarita, CA)
```
1 post; text 73 B (limit 91 B); encrypted payload 83 B.

