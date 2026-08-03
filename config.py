"""Central config. Edit these values, then run collect.py and build_db.py."""
import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

RIOT_API_KEY = os.getenv("RIOT_API_KEY", "")

# --- Routing ----------------------------------------------------------------
# Platform routing  -> League / Summoner endpoints (e.g. kr, euw1, na1)
# Regional routing  -> Match-V5 / Account-V1 (americas, asia, europe)
# Keep the two consistent:  kr,jp1 -> asia | euw1,eun1,tr1,ru -> europe | na1,br1,la1,la2 -> americas
PLATFORM = "kr"
REGIONAL = "asia"

# --- What to collect --------------------------------------------------------
QUEUE_NAME = "RANKED_SOLO_5x5"   # for League-V4 endpoints
QUEUE_ID = 420                   # Ranked Solo/Duo, for Match-V5 filtering

# Tier buckets to compare. Each key becomes the `source_tier` label in the DB.
#   "apex"    -> pulls from challenger / grandmaster / master leagues
#   "entries" -> pulls one tier + division via the league entries endpoint
TARGET_TIERS = {
    "high": {"type": "apex", "apex": "master"},               # master and above
    "mid":  {"type": "entries", "tier": "DIAMOND", "division": "II"},
}

SEED_PLAYERS_PER_TIER = 40       # players seeded from each bucket
MATCHES_PER_PLAYER = 15          # recent ranked match ids pulled per player
MAX_MATCHES = 2500               # hard cap for the whole run (keep MVP small)

FETCH_TIMELINE = False           # True unlocks per-minute (@10 min) features, ~2x calls

# --- Politeness -------------------------------------------------------------
# Dev keys are ~20 req/s, but the tighter bucket (~100 req / 2 min) is what
# actually bites. 1.3s between calls keeps you comfortably under it.
SLEEP_BETWEEN_CALLS = 1.3

# --- Paths ------------------------------------------------------------------
DATA_DIR = "data"
RAW_MATCH_DIR = os.path.join(DATA_DIR, "raw", "matches")
RAW_TIMELINE_DIR = os.path.join(DATA_DIR, "raw", "timelines")
MANIFEST_PATH = os.path.join(DATA_DIR, "manifest.json")
DB_PATH = os.path.join(DATA_DIR, "lol.db")

# --- Analysis filter (build_db.py) ------------------------------------------
# Keep one patch for a clean meta. gameVersion looks like "15.1.652.4001".
# Set the prefix once you know which patch dominates your data, or None for all.
PATCH_PREFIX = "16.15"
