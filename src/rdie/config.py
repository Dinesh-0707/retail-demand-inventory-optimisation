"""Central configuration: paths, forecast horizon, quantile levels and cost assumptions."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROC = ROOT / "data" / "processed"
OUT = ROOT / "data" / "outputs"
MODELS_DIR = ROOT / "models"
SQL_DIR = ROOT / "sql"
DOCS_DIR = ROOT / "docs"
WEB_DATA = ROOT / "dashboard" / "public" / "data"
DB_PATH = DATA_PROC / "rdie.duckdb"

HORIZON = 28            # forecast horizon in days (M5 convention)
N_FOLDS = 3             # rolling-origin folds; each fold = one 28-day window
MIN_TRAIN_IDX = 400     # first day used for training (needs lag_364 + rolling history)
QUANTILES = [0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99]

# --- Inventory cost assumptions (ASSUMED, not observed in M5; edit to match a real retailer) ---
CATEGORY_COSTS = {
    #            unit cost / price, annual holding rate (capital + space + spoilage)
    "FOODS":     {"cost_ratio": 0.72, "hold_rate": 0.40},
    "HOBBIES":   {"cost_ratio": 0.60, "hold_rate": 0.25},
    "HOUSEHOLD": {"cost_ratio": 0.62, "hold_rate": 0.22},
}
GOODWILL_FRAC = 0.10    # extra lost-sale penalty as a fraction of price (customer goodwill)
ORDER_COST = 3.0        # fixed cost per replenishment order line
