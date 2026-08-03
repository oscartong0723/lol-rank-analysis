"""
Phase 1 - data collection.

Seeds players from chosen rank buckets, pulls their recent ranked match IDs,
and caches the raw match (and optional timeline) JSON to disk. Re-running skips
anything already cached, so it is safe to stop and resume at any time.

Usage:
    export RIOT_API_KEY=RGAPI-xxxxxxxx    # dev keys expire every 24h, regenerate
    python collect.py
"""
import json
import os
import time

from riotwatcher import LolWatcher, ApiError

import config


def ensure_dirs():
    for d in (config.RAW_MATCH_DIR, config.RAW_TIMELINE_DIR):
        os.makedirs(d, exist_ok=True)


def load_manifest():
    if os.path.exists(config.MANIFEST_PATH):
        with open(config.MANIFEST_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_manifest(manifest):
    with open(config.MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)


def safe_call(fn, *args, **kwargs):
    """Call a riotwatcher method, retrying politely on rate limits / transient errors."""
    for _ in range(6):
        try:
            result = fn(*args, **kwargs)
            time.sleep(config.SLEEP_BETWEEN_CALLS)
            return result
        except ApiError as err:
            code = err.response.status_code
            if code == 429:
                wait = int(err.response.headers.get("Retry-After", 10))
                print(f"  [429] rate limited, sleeping {wait}s")
                time.sleep(wait + 1)
            elif code in (500, 502, 503, 504):
                print(f"  [{code}] server hiccup, retrying in 5s")
                time.sleep(5)
            elif code in (401, 403):
                raise SystemExit(
                    "  [auth] 401/403 - your dev key is probably expired. "
                    "Regenerate it at developer.riotgames.com and update RIOT_API_KEY."
                )
            else:
                print(f"  [{code}] unexpected error: {err}")
                return None
    print("  giving up after repeated errors")
    return None


def get_seed_puuids(lol, bucket_name, spec):
    """Return a list of puuids for one tier bucket."""
    if spec["type"] == "apex":
        apex = spec["apex"]
        if apex == "challenger":
            league = safe_call(lol.league.challenger_by_queue, config.PLATFORM, config.QUEUE_NAME)
        elif apex == "grandmaster":
            league = safe_call(lol.league.grandmaster_by_queue, config.PLATFORM, config.QUEUE_NAME)
        else:  # master
            league = safe_call(lol.league.masters_by_queue, config.PLATFORM, config.QUEUE_NAME)
        entries = (league or {}).get("entries", [])
    else:  # a specific tier / division
        entries = safe_call(
            lol.league.entries,
            config.PLATFORM, config.QUEUE_NAME, spec["tier"], spec["division"],
        ) or []

    puuids = []
    for entry in entries[: config.SEED_PLAYERS_PER_TIER]:
        # Newer API returns puuid directly; older responses only have summonerId.
        puuid = entry.get("puuid")
        if not puuid and entry.get("summonerId"):
            summ = safe_call(lol.summoner.by_id, config.PLATFORM, entry["summonerId"])
            puuid = (summ or {}).get("puuid")
        if puuid:
            puuids.append(puuid)
    print(f"  {bucket_name}: {len(puuids)} seed players")
    return puuids


def collect():
    if not config.RIOT_API_KEY:
        raise SystemExit("Set RIOT_API_KEY (export RIOT_API_KEY=RGAPI-...).")

    ensure_dirs()
    lol = LolWatcher(config.RIOT_API_KEY)
    manifest = load_manifest()

    # 1) gather unique match ids per tier bucket (first bucket that sees a game wins)
    match_source = {}
    for bucket_name, spec in config.TARGET_TIERS.items():
        print(f"Seeding bucket '{bucket_name}'...")
        for puuid in get_seed_puuids(lol, bucket_name, spec):
            ids = safe_call(
                lol.match.matchlist_by_puuid,
                config.REGIONAL, puuid,
                queue=config.QUEUE_ID, count=config.MATCHES_PER_PLAYER,
            ) or []
            for mid in ids:
                match_source.setdefault(mid, bucket_name)
    print(f"Discovered {len(match_source)} unique match ids.")

    # 2) fetch + cache each match, respecting the global cap
    fetched = 0
    for mid, source_tier in match_source.items():
        if fetched >= config.MAX_MATCHES:
            print("Hit MAX_MATCHES cap.")
            break

        path = os.path.join(config.RAW_MATCH_DIR, f"{mid}.json")
        if os.path.exists(path):
            manifest.setdefault(mid, source_tier)
            continue

        match = safe_call(lol.match.by_id, config.REGIONAL, mid)
        if not match:
            continue
        with open(path, "w", encoding="utf-8") as f:
            json.dump(match, f)
        manifest[mid] = source_tier
        fetched += 1

        if config.FETCH_TIMELINE:
            tpath = os.path.join(config.RAW_TIMELINE_DIR, f"{mid}.json")
            if not os.path.exists(tpath):
                tl = safe_call(lol.match.timeline_by_match, config.REGIONAL, mid)
                if tl:
                    with open(tpath, "w", encoding="utf-8") as f:
                        json.dump(tl, f)

        if fetched % 25 == 0:
            save_manifest(manifest)
            print(f"  cached {fetched} new matches...")

    save_manifest(manifest)
    print(f"Done. Cached {fetched} new matches this run. "
          f"Total in manifest: {len(manifest)}.")


if __name__ == "__main__":
    collect()
