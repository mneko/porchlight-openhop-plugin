# Changelog

## 0.13.0

Porchlight follows the new [openHop plugin catalogue policy](https://docs.openhop.dev/projects/openhop-repeater/plugin-catalogue-policy/):
it speaks only when it helps, only to people nearby, and never louder than its owner chooses. This release also
fixes the two issues from the catalogue review of 0.12.0. Existing porches stop posting announcements after this update
until their owner turns them on.

- **Turn off stays off.** A Save that finished after Turn off could light the porch again: it wrote back the Light
  request it had read earlier. The porch now acts only on a request newer than the last one it handled, so it stays
  dark until its owner presses Light the porch again, even after a restart.
- **Bots no longer decide the busiest list.** Posts from senders in `ignore_names` and from porches already didn't
  count toward a channel's number, but they still decided which channels showed "100+" and ranked first. A channel
  of mostly bot posts could push a busy people channel off the list. Now "100+" means 100 people's posts inside the
  window, and every other channel is ranked by people's posts only.
- **Bot names on the porch page.** Owners list the senders that are bots (`ignore_names`, which until now could only
  be edited in openHop's raw plugin settings); their posts don't count toward the busiest list and they get no answer.
  The page now says plainly that bots are known by name only, and asks for help with better bot detection on
  [GitHub](https://github.com/mutiny19/porchlight-openhop-plugin/issues).
- **Answers stay near: 4 hops by default.** Porchlight answers knocks and names only from people within 4 repeater
  hops by default. Owners can choose 0, 2, 4, 6 or 8 (the most) on the porch page; 0 = only people
  heard directly. A knock whose path openHop
  couldn't record gets no answer. Porchlight is limited to 30 posts an hour and is meant for discovery and sharing.
- **An answer takes 3 posts at most.** Owners can set 1 to 4 on the porch page. Real answers take 1 to 3; a longer
  list is cut short at the end, and lists are ranked, so the least busy channels go first. Names sent in with the
  same result now share one sentence ("#a, #b added to Porchlight Area"), so three names still fit.
- **Announcements are off by default, and capped when on.** Following the openHop catalogue policy, a porch no longer
  posts unsolicited announcements unless its owner turns them on (Announce new and returning channels, on the porch
  page). Installs updated from 0.12.0 stop announcing too until their owner opts in. Turned on, a porch announces a
  channel heard for the first time, or again after a quiet spell (a `#tornadowatch` that suddenly appears is worth
  hearing about). Neighbouring porches learn the name from the post, so each mesh builds its own list of channels
  from its porches and its people. The owner sets the pace: 1 to 4 an hour (default 2) and 1 to 12 a day (default 6).
  The count survives a restart and sits inside the hourly limit on all posts (30). Answers to knocks are not affected.
- **People can name region scopes.** `porchlight region <name>` (or `scope`) suggests the name of a region scope
  used nearby. Every porch that hears it tests the name against the scoped packets it kept (a year, up to 500) and
  remembers it, matched or not, so `porchlight regions` shows that region by name from then on, including packets
  heard later. One porch answers (`Region in-ind learned: 37 scoped packets heard here`). Each mesh collects the scopes
  really in use from its own people, with no central list, ready for when region scopes become common. Help now ends
  with `Scopes: porchlight regions, or porchlight region <name> to add`.
- **Listening has no hop limit; answering does.** Channels, names and region names sent in are heard and recorded
  however far away they came from; only people within the owner's hop limit get an answer.
- **Optional region scope.** Owners whose mesh uses region scopes can enter one on the porch page; every post then
  carries that scope and only repeaters carrying the region relay it. Empty by default: posts are a plain flood that
  every repeater relays, so nobody on a mesh without scopes is left out. Use it with care: a scope can keep answers
  from newcomers and travellers who don't know the local scopes yet, the people Porchlight is for. Porchlight's
  `porchlight regions` answer shares the scopes it hears, which helps people learn them.
- **Every message Porchlight can send** is listed in [docs/MESSAGES.md](docs/MESSAGES.md), typical and longest, with
  its trigger and size, generated from the code (a test keeps it current). An answer cut short by the post cap now
  ends with an ellipsis instead of a stray comma, and a channel heard here is confirmed in one post
  (`#name added to Porchlight Area, 23 msgs here`). Several names sent at once share one sentence.
- **What's new on the porch page.** The header shows the installed version; it opens these notes, and is marked
  after an update until read.

## 0.12.0

- **The owner sets the busiest list on the porch page** ([#1](https://github.com/mutiny19/porchlight-openhop-plugin/issues/1)):
  how many channels to list (3 to 10, default 4) and over what window (a day to a week). 3 is the least an owner can
  pick; a porch that has heard fewer channels lists what it has.
- **Busy channels show "100+".** A channel keeps its last 100 messages, so a channel with more than that in the
  window used to show only the part still kept (and lose places to quieter channels). Now it shows `#name 100+` and
  ranks above every channel with an exact count; channels at 100+ are ordered by how many people posted.
- **Busiest is ranked over 7 days and "new" covers 3 days** (were 3 and 7). Installs that still have the old defaults
  saved (`top_hours` 72, `newest_days` 7) move to the new ones; a window the owner saves on the porch page is kept.
- **Announcements say why** ([#2](https://github.com/mutiny19/porchlight-openhop-plugin/issues/2)):
  `#name (heard for the first time near Area)` or `#name (heard again near Area after 9 days)` instead of
  `#name (Area)`. The new text keeps the `#name (...)` shape, so porches on 0.11.x still recognise it and stay quiet.
- **Fewer double announcements.** Two porches could announce the same channel seconds apart: the check for another
  porch's announcement ran before the wait for quiet air. It now runs again right before sending, after one more look
  at the packet log.
- **Clearer instructions on the porch page** ([#3](https://github.com/mutiny19/porchlight-openhop-plugin/issues/3)):
  what people can send in #porchlight and what the porch posts without a knock, plus a Save button for the area name
  and the busiest-list settings. The on-air `help` answer is unchanged.

## 0.11.3

Fix from the third catalogue review.

- **A Remove failure recorded by the page holds after Connect again.** When openHop refused Porchlight's token, the
  page removed the companion with the owner's sign-in and recorded any failure in the settings. After Connect again
  the backend could retry, see openHop's empty in-memory list and report success while the companion might still be
  saved. Now the backend counts a failure recorded by either path, so its retry follows the same rule (a delete that
  succeeds, or an empty list after openHop restarted), and it reports which failure it cleared. The page drops its own
  failure, and revokes the token, only when the backend confirms it covered that failure; otherwise the page checks
  for itself and keeps the failure and the token.

## 0.11.2

Fixes from the second catalogue review.

- **Missing settings no longer erase private channels.** If `config.json` is missing when Porchlight starts on an
  existing install, it keeps the saved channels and their messages and reads the settings again on the next pass,
  instead of applying empty settings. After three tries the page says the settings file is missing. A genuinely fresh
  install (no settings ever saved) starts as before.
- **Turn off cancels sends already under way.** Turn off and the moment of sending exclude each other: once Turn off is
  done, no post that hadn't yet reached openHop's send API goes out, including one waiting on the channel-slot check,
  and none of an answer that was asked before the Turn off, even if the porch is lit again meanwhile.
- **Asking for one part again (`porchlight 1 of 2`) waits its turn.** It goes out after any answer already under way and
  is checked against the hourly cap the same way, so it can't use a post that answer still needs.
- **A failed Remove stays failed.** A delete that fails is reported even if openHop's companion list then comes back
  empty (openHop can drop it from the list and still keep it in its saved config). The failure is kept, so Remove can
  try again, and clears when a later delete succeeds or the list is still empty after openHop restarts. The page's own
  fallback (when openHop refuses Porchlight's token) works the same way and keeps the token for the retry.
- Documented: if saving the hourly count fails right after a post, a restart can forget that post (README, Safety).

## 0.11.1

Fixes from the openHop plugin catalogue review.

- **The hourly cap counts every transmission and survives a restart.** Porchlight no longer resends answers, so
  `max_posts_per_hour` covers everything it sends. The last hour's posts are kept in `porch.json`, so restarting
  doesn't reset the count.
- **No resends, and porches never contact CoreScope.** The resend check depended on hearing a relay, and the relay
  that carried a post is often out of the repeater's hearing, so it mostly resent answers people already had. Removed
  with it: the `reach_check_url`, `reach_observer` and `local_repeaters` settings and the CoreScope name-source type
  (an existing CoreScope source shows as failed, with a note to remove it). CoreScope names now reach every porch
  through the shared names catalogue below.
- **Turn off works while openHop's API fails.** Turn off, Remove and Light the porch are handled on every pass even
  when reading the packet log fails (a refused token, an openHop restart).
- **Private channel keys follow the settings.** A changed key replaces the old one, and a removed private channel goes
  with its key and messages, including from the saved state. A settings file caught mid-write no longer counts as
  empty settings, not even while Porchlight starts.
- **Remove always finishes.** A companion that isn't there (the porch was never lit, or an earlier Remove deleted it)
  counts as removed, so the page goes on to revoke the API token.
- **The API token is never forgotten while it may still work.** If revoking it fails, the page says so and keeps the
  token and its id so Remove can try again; a token openHop no longer has (404) counts as revoked. If Connect makes a
  token but can't save the settings, it revokes that token.
- **Remove works after the token was revoked outside Porchlight.** When openHop refuses Porchlight's token, the page
  removes the companion with the owner's dashboard sign-in, so Remove still finishes.
- The settings dialog's API token field is gone (0.10.2 removed it from the porch dialog only): a pasted token has
  no id, so Remove couldn't revoke it. **Connect** is the only way in.
- **One shared names catalogue.** Porches get channel names from one place, rebuilt daily by a GitHub job: the community
  channel catalog and the names public CoreScope instances have seen, plus the extended guess list. A porch reads a
  small index daily and downloads only a part that changed, checked against its SHA-256. Names are only ever added.
  CoreScope is read once a day by the job, never by porches. A name in the catalogue is only tried: a channel still
  counts as new on a porch only when that porch first decodes it. New default `name_sources`; an existing install
  keeps its own list until it adds the new source.
- **An answer goes out whole or not at all at the hourly cap**, never stopping half way.
- **Nothing in an answer is cut.** Channel lists, the newest names, new regions, help and replies to names sent in
  go out in full; what doesn't fit one message continues in the next (cut between channels, never inside one). Only
  the first message carries `@[who]`, which leaves more room in the rest; follow-ups have their `2/3` label.
- **Names sent in: every porch that heard the channel answers.** Each says what its own repeater heard. Porches that
  heard none of the names stay quiet, except the nearest one confirms the names were added when nobody else answered.
- **Porches never answer each other, even under another name.** Besides ignoring senders named Porchlight, a porch
  ignores anything shaped like Porchlight's own output (`@[who] ...` answers, `2/3` parts, `#name (Area)`).
- **`knock` and `knock knock` are knocks too**, when they are the whole message ("knock it off" is not).
- Tests for each of these, including the page's token handling run in node against a fake openHop.

## 0.11.0

- **Updates for GitHub installs.** openHop checks for updates only for plugins installed from its catalogue, so a
  wheel installed with **Install wheel** never heard of a new version. Porchlight now checks this repository's latest
  release once a day and, for those installs only, shows **Update to x.y.z** on its page. One press downloads the
  wheel (from this repository only, a code constant), checks its SHA-256 against the release, and installs and
  restarts it through openHop's plugin API. Catalogue installs are left to openHop.
- **Finds openHop's API by itself.** `api_base` now defaults to empty, meaning: read `http.port` and `http.host`
  from openHop's config, falling back to `127.0.0.1:8000`. A moved port or the Home Assistant add-on needs no
  setting. An `api_base` you set still wins.
- README: install from the catalogue or straight from GitHub, Home Assistant notes, how updates work.

## 0.10.2

- Lighting the porch sets the companion's path hash mode to the repeater's own. New companions start on 1-byte paths,
  so a repeater using 2-byte paths had a companion that didn't match it. To pick up a later change, light the porch again.
- **Remove** says "Removed" and revokes the token only once the companion is really gone. If Porchlight doesn't confirm
  it, or openHop refuses, the page says so and keeps the token so Remove can be tried again.
- The optional token field is gone: **Connect** is the only way in, so Remove can always revoke the token.

## 0.10.1

- Names dropped from a name list (or a removed source) stop being tried right away, instead of at the next
  settings change.

## 0.10.0 (not released)

- **Extended name list:** about 170,000 likely hashtag channel names (numbers, everyday words, places, and the
  `#townmesh` / `#town-wx` / `#de-town` patterns people use), built by `tools/build_names.py`, attached to every
  release and downloaded weekly by every porch as the default name source "Porchlight extended names".
- Topics people name channels after, beyond places and words: `tools/topics.txt` (radio services like `#gmrs`,
  `#frs`, `#murs`, ham modes and nets, emergency and weather, LoRa hardware, hobbies), with plurals, plus topic
  suffixes on big places (`#ohio-skywarn`, `#indianapolis-gmrs`).
- New name source type `list`: a plain-text file, one name per line, optionally gzipped.
- A guessed name must decode to a real channel message (sender, text, timestamp after 2020), so a big list can't
  produce false channels.
- New names are tried only against stored messages with the same channel hash (seconds instead of hours).

## 0.9.2

- Light the porch tries up to three times, each with a new key and a free port. Until openHop restarts, a deleted
  companion keeps its one-byte key prefix reserved, so a new companion whose random key repeats it is saved but
  never started.

## 0.9.1 (not released)

- Light the porch picks a companion port nothing is listening on, and counts the porch as lit only when openHop
  knows the companion by name. openHop keeps a deleted companion's port busy until it restarts, so after Remove a
  new companion on the same port never started and every post failed with 404.
- A post that fails because openHop no longer knows the companion turns the porch off with a clear reason.

## 0.9.0 (not released)

- **Connect button.** Porchlight creates its own openHop API token (named `porchlight`) with the dashboard sign-in, so
  setup is Connect, then Light the porch. Pasting your own token still works.
- **Remove** now also revokes the token Connect made, after the companion is deleted, so uninstalling leaves nothing
  behind in openHop.
- The plugin page loads nothing from the internet (system fonts), so it works on an off-grid repeater.
- The built-in name list is general words only; local place names come from the name sources.
- The manifest's default settings now match `config.default.json`; tests check the versions and defaults agree.
- A fresh install announces nothing for its first 30 minutes: its first scan names many channels at once, and
  that isn't news (no burst of posts in #porchlight).
- Light the porch works on a repeater with no location set, as long as an area name is typed.
- Logo (`ui/logo.svg`).

## 0.8.1

- Every post fits one 99-byte packet; longer answers go out as numbered parts (`1/2`), spaced apart.
- A resend is the identical packet (same text and timestamp), so nobody sees it twice.
- Optional CoreScope check (`reach_check_url`, `reach_observer`) before resending.
- Help and a knock in the same minute both get an answer.

## 0.8.0

- First release as a stand-alone openHop plugin: Porchlight answers in `#porchlight` through its own companion.
