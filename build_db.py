"""
Phase 2 - build the analysis database.

Reads cached match JSON, keeps one queue / one patch, and flattens everything
into two SQLite tables:
    matches       - one row per game
    participants  - one row per player per game (10 rows / game)

Then you drive the analysis with SQL, e.g.
    SELECT source_tier, AVG(gold) FROM participants WHERE win = 1 GROUP BY source_tier;

Usage:
    python build_db.py
"""
import glob
import json
import os
import sqlite3

import pandas as pd

import config


# Challenge fields worth grabbing when present. They give early-game signal
# without needing the timeline. Missing keys are simply left null.
CHALLENGE_FIELDS = [
    "goldPerMinute",
    "kda",
    "laneMinionsFirst10Minutes",
    "maxCsAdvantageOnLaneOpponent",
    "earlyLaningPhaseGoldExpAdvantage",
    "visionScorePerMinute",
    "damagePerMinute",
    "teamDamagePercentage",
]


def load_manifest():
    if os.path.exists(config.MANIFEST_PATH):
        with open(config.MANIFEST_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def patch_ok(game_version):
    if config.PATCH_PREFIX is None:
        return True
    return str(game_version).startswith(config.PATCH_PREFIX)


def build():
    manifest = load_manifest()
    files = glob.glob(os.path.join(config.RAW_MATCH_DIR, "*.json"))
    if not files:
        raise SystemExit("No cached matches found. Run collect.py first.")

    match_rows, part_rows = [], []

    for path in files:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        info = data.get("info", {})
        meta = data.get("metadata", {})
        match_id = meta.get("matchId") or os.path.splitext(os.path.basename(path))[0]

        if info.get("queueId") != config.QUEUE_ID:
            continue
        if not patch_ok(info.get("gameVersion")):
            continue

        source_tier = manifest.get(match_id, "unknown")
        duration_min = round(info.get("gameDuration", 0) / 60, 2)

        # team-level objectives (first blood / first tower / dragons / barons)
        obj = {}
        for team in info.get("teams", []):
            o = team.get("objectives", {})
            obj[team.get("teamId")] = {
                "first_blood": o.get("champion", {}).get("first"),
                "first_tower": o.get("tower", {}).get("first"),
                "first_dragon": o.get("dragon", {}).get("first"),   # clean early objective
                "dragons": o.get("dragon", {}).get("kills"),        # total (outcome-contaminated)
                "barons": o.get("baron", {}).get("kills"),
            }

        match_rows.append({
            "match_id": match_id,
            "source_tier": source_tier,
            "game_version": info.get("gameVersion"),
            "queue_id": info.get("queueId"),
            "duration_min": duration_min,
            "game_creation": info.get("gameCreation"),
        })

        for p in info.get("participants", []):
            cs = (p.get("totalMinionsKilled", 0) or 0) + (p.get("neutralMinionsKilled", 0) or 0)
            ch = p.get("challenges", {}) or {}
            team_obj = obj.get(p.get("teamId"), {})
            row = {
                "match_id": match_id,
                "source_tier": source_tier,
                "puuid": p.get("puuid"),
                "champion": p.get("championName"),
                "position": p.get("teamPosition") or p.get("individualPosition"),
                "team_id": p.get("teamId"),
                "win": int(bool(p.get("win"))),
                "kills": p.get("kills"),
                "deaths": p.get("deaths"),
                "assists": p.get("assists"),
                "gold": p.get("goldEarned"),
                "cs": cs,
                "vision_score": p.get("visionScore"),
                "dmg_to_champs": p.get("totalDamageDealtToChampions"),
                "champ_level": p.get("champLevel"),
                "team_first_blood": team_obj.get("first_blood"),
                "team_first_tower": team_obj.get("first_tower"),
                "team_first_dragon": team_obj.get("first_dragon"),
                "team_dragons": team_obj.get("dragons"),
                "team_barons": team_obj.get("barons"),
            }
            for cf in CHALLENGE_FIELDS:
                row[cf] = ch.get(cf)
            part_rows.append(row)

    matches_df = pd.DataFrame(match_rows)
    parts_df = pd.DataFrame(part_rows)
    print(f"Kept {len(matches_df)} matches / {len(parts_df)} participant rows "
          f"after queue + patch filtering.")

    os.makedirs(config.DATA_DIR, exist_ok=True)
    con = sqlite3.connect(config.DB_PATH)
    matches_df.to_sql("matches", con, if_exists="replace", index=False)
    parts_df.to_sql("participants", con, if_exists="replace", index=False)

    # sanity check: win rate per bucket should sit near 0.5 (5 win / 5 lose per game)
    print("\nWin rate by source tier (sanity check, expect ~0.5):")
    for tier, wr in con.execute(
        "SELECT source_tier, ROUND(AVG(win), 3) FROM participants GROUP BY source_tier"
    ):
        print(f"  {tier}: {wr}")

    con.close()
    print(f"\nWrote {config.DB_PATH}. Query it with any SQLite tool or pandas.read_sql.")


if __name__ == "__main__":
    build()
