import csv
import io
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "termometro-historico.json"

FRED_SERIES = {
    "vix": "VIXCLS",
    "curva_10_3": "T10Y3M",
    "paro_eeuu": "ICSA",
    "ciclo_g7": "G7LOLITOAASTSAM",
    "cpi_us": "CPIAUCSL",
}

THRESHOLDS = {
    "animo_bolsa":    {"dir": "high", "min": 25,   "u1": 45,    "u2": 55,    "max": 75},
    "animo_cripto":   {"dir": "high", "min": 25,   "u1": 45,    "u2": 55,    "max": 75},
    "vix":            {"dir": "low",  "min": 14,   "u1": 18,    "u2": 23,    "max": 30},
    "vol_bonos":      {"dir": "low",  "min": 75,   "u1": 95,    "u2": 115,   "max": 140},
    "credito_eeuu":   {"dir": "low",  "min": 3.0,  "u1": 4.0,   "u2": 5.5,   "max": 8.0},
    "credito_eu":     {"dir": "low",  "min": 3.0,  "u1": 4.0,   "u2": 5.5,   "max": 8.0},
    "fin_eeuu":       {"dir": "low",  "min": -0.5, "u1": -0.25, "u2": 0.0,   "max": 0.5},
    "acciones_alza":  {"dir": "high", "min": 20,   "u1": 40,    "u2": 60,    "max": 80},
    "ciclo_g7":       {"dir": "high", "min": 99.0, "u1": 99.7,  "u2": 100.3, "max": 101.0},
    "curva_10_3":     {"dir": "high", "min": -0.5, "u1": 0.0,   "u2": 0.75,  "max": 1.5},
    "riesgo_recesion":{"dir": "low",  "min": 0.0,  "u1": 0.17,  "u2": 0.33,  "max": 0.5},
    "pib_eeuu":       {"dir": "high", "min": 0.0,  "u1": 1.0,   "u2": 2.0,   "max": 3.0},
    "paro_eeuu":      {"dir": "low",  "min": 210,  "u1": 250,   "u2": 300,   "max": 375},
    "confianza_eeuu": {"dir": "high", "min": 60,   "u1": 70,    "u2": 82,    "max": 92},
    "inflacion_eeuu": {"dir": "low",  "min": 0.5,  "u1": 1.5,   "u2": 2.5,   "max": 3.5},
    "inflacion_eu":   {"dir": "low",  "min": 0.5,  "u1": 1.5,   "u2": 2.5,   "max": 3.5},
}

DEFAULT_SEED_MONTH = {
    "items": {
        "animo_bolsa":    {"val": 54,    "color": "amber", "label": "Neutral",        "score": 54},
        "animo_cripto":   {"val": 16,    "color": "red",   "label": "Miedo extremo",  "score": 16},
        "vix":            {"val": 14.82, "color": "green", "label": "Calma",          "score": 85},
        "vol_bonos":      {"val": 82.73, "color": "green", "label": "Calma",          "score": 82},
        "credito_eeuu":   {"val": 3.6,   "color": "green", "label": "Baja",           "score": 78},
        "credito_eu":     {"val": 3.5,   "color": "green", "label": "Baja",           "score": 80},
        "fin_eeuu":       {"val": -0.44, "color": "green", "label": "Holgadas",       "score": 86},
        "acciones_alza":  {"val": 58,    "color": "amber", "label": "La mitad",       "score": 58},
        "ciclo_g7":       {"val": 100.82,"color": "green", "label": "Bueno",          "score": 76},
        "curva_10_3":     {"val": 0.58,  "color": "amber", "label": "Plana",          "score": 56},
        "riesgo_recesion":{"val": -0.03, "color": "green", "label": "Muy bajo",       "score": 88},
        "pib_eeuu":       {"val": 0.8,   "color": "amber", "label": "Débil",          "score": 42},
        "paro_eeuu":      {"val": 181,   "color": "green", "label": "Muy bajo",       "score": 86},
        "confianza_eeuu": {"val": 56.4,  "color": "red",   "label": "Baja",           "score": 34},
        "inflacion_eeuu": {"val": 3.7,   "color": "red",   "label": "Alta",           "score": 24},
        "inflacion_eu":   {"val": 3.7,   "color": "red",   "label": "Alta",           "score": 25},
    },
    "countries": [
        ["EE. UU.", "exp", 100.8, 3.7, "4,0% (-0,5)", "+2,3%", "4,13%", "+0,4%", "4,97%", "+7,6%"],
        ["Zona euro", "exp", 100.6, 3.6, "6,6% (+0,3)", "+1,3%", "2,75%", "-0,9%", "-", "+8,8%"],
        ["España", "con", 99.4, 4.1, "10,3% (+0,1)", "+2,7%", "2,75%", "-1,3%", "3,89%", "+13,6%"],
        ["Alemania", "exp", 101.1, 2.7, "4,1% (+0,3)", "+1,1%", "2,75%", "+0,1%", "3,30%", "+8,0%"],
        ["Francia", "exp", 100.8, 3.1, "8,3% (+0,3)", "-0,2%", "2,75%", "-0,4%", "4,82%", "+3,3%"],
        ["Italia", "con", 99.6, 5.6, "6,5% (+0,8)", "+0,9%", "2,75%", "-2,8%", "4,68%", "+15,2%"],
        ["Reino Unido", "exp", 101.2, 3.6, "4,6% (-0,4)", "+1,9%", "4,00%", "+0,4%", "5,20%", "+10,9%"],
        ["Japón", "enf", 100.1, 2.6, "2,4% (-0,2)", "+1,2%", "1,50%", "-1,1%", "2,64%", "+19,2%"],
        ["China", "con", 96.5, 0.6, "-", "-", "3,00%", "+2,4%", "-", "-10,3%"],
        ["India", "exp", 102.1, 6.1, "-", "+7,9%", "5,50%", "-0,6%", "7,28%", "-2,6%"],
        ["Corea del Sur", "enf", 101.3, 2.7, "2,5% (-0,2)", "+3,5%", "3,25%", "+0,5%", "3,90%", "+24,3%"],
        ["Australia", "con", 100.0, 3.9, "4,9% (+0,6)", "+1,9%", "4,85%", "+0,9%", "4,99%", "+3,5%"],
        ["Brasil", "enf", 102.1, 4.8, "-", "-", "13,75%", "+8,9%", "-", "+4,0%"],
        ["México", "enf", 102.2, 3.9, "-", "-", "6,25%", "+2,4%", "-", "+8,4%"],
        ["Canadá", "exp", 101.5, 2.4, "-", "-", "2,75%", "+0,4%", "-", "+11,2%"],
        ["Turquía", "exp", 101.0, 30.1, "-", "-", "36,00%", "+5,9%", "-", "-0,7%"],
        ["Indonesia", "con", 98.4, 3.0, "-", "-", "6,25%", "+3,2%", "-", "-40,0%"],
    ],
    "breadth": {"us": 58, "eu": 67, "asia": 49, "exp": 47.1, "con": 29.4, "enf": 23.5},
    "ranges": [
        ["Oro", 0.35, -16.0], ["Cobre", 0.62, -0.6], ["Petróleo Brent", 0.90, 46.6],
        ["Gas EE. UU.", 0.25, -26.5], ["Trigo", 0.55, 7.3], ["Dólar (índice)", 0.72, 8.2],
        ["Plata", 0.22, -38.3], ["Bitcoin", 0.12, -43.2], ["Bolsa mundial", 0.80, 6.7],
        ["Bonos EE. UU.", 0.45, -9.5],
    ],
}


def fetch_text(url: str, timeout: int = 25) -> str | None:
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json,text/csv,*/*"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except Exception as exc:
        print(f"[WARN] Fallo descargando {url}: {exc}")
        return None


def fetch_fred_series(series_id: str) -> list[float]:
    txt = fetch_text(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}")
    if not txt:
        return []
    vals: list[float] = []
    reader = csv.reader(io.StringIO(txt))
    next(reader, None)
    for row in reader:
        if len(row) >= 2 and row[1] not in ("", ".", "NaN"):
            try:
                vals.append(float(row[1]))
            except ValueError:
                pass
    return vals


def fetch_eurostat_hicp_ea_yoy() -> float | None:
    url = (
        "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
        "prc_hicp_manr?format=JSON&coicop=CP00&geo=EA"
    )
    txt = fetch_text(url)
    if not txt:
        return None
    try:
        data = json.loads(txt)
        values: dict[str, float] = data.get("value", {})
        if not values:
            return None
        last_key = sorted(values.keys(), key=lambda k: int(k))[-1]
        return round(float(values[last_key]), 1)
    except Exception as exc:
        print(f"[WARN] Error parseando Eurostat HICP: {exc}")
        return None


def fetch_ecb_deposit_rate() -> float | None:
    url = (
        "https://data-api.ecb.europa.eu/service/data/FM/"
        "B.U2.EUR.4F.KR.DFR.LEV?format=csvdata&lastNObservations=5"
    )
    txt = fetch_text(url)
    if not txt:
        return None
    try:
        reader = csv.DictReader(io.StringIO(txt))
        last_val = None
        for row in reader:
            raw = row.get("OBS_VALUE")
            if raw not in (None, "", "NaN"):
                last_val = float(raw)
        return round(last_val, 2) if last_val is not None else None
    except Exception as exc:
        print(f"[WARN] Error parseando BCE DFR: {exc}")
        return None


def score_and_color(ind_id: str, val: float) -> tuple[int, str]:
    cfg = THRESHOLDS.get(ind_id)
    if not cfg:
        return 50, "amber"

    lo, u1, u2, hi = cfg["min"], cfg["u1"], cfg["u2"], cfg["max"]
    span = (hi - lo) if hi != lo else 1.0

    if cfg["dir"] == "high":
        norm = (val - lo) / span
        if val >= u2:
            color = "green"
        elif val <= u1:
            color = "red"
        else:
            color = "amber"
    else:
        norm = (hi - val) / span
        if val <= u1:
            color = "green"
        elif val >= u2:
            color = "red"
        else:
            color = "amber"

    score = max(0, min(100, round(norm * 100)))
    return score, color


def update_item_metrics(items: dict, ind_id: str, val: float, source_tag: str) -> None:
    entry = items.setdefault(ind_id, {})
    entry["val"] = val
    score, color = score_and_color(ind_id, val)
    entry["score"] = score
    entry["color"] = color
    labels = {
        "green": f"Favorable ({source_tag})",
        "amber": f"Intermedio ({source_tag})",
        "red":   f"Tenso ({source_tag})",
    }
    entry["label"] = labels[color]


def main() -> None:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    store = json.loads(DATA_PATH.read_text(encoding="utf-8")) if DATA_PATH.exists() else {}
    months = sorted(store.keys())
    month_key = datetime.now(timezone.utc).strftime("%Y-%m")

    base = json.loads(json.dumps(store[months[-1]])) if months else json.loads(json.dumps(DEFAULT_SEED_MONTH))
    items = base.setdefault("items", {})

    vix_vals = fetch_fred_series(FRED_SERIES["vix"])
    if vix_vals:
        update_item_metrics(items, "vix", round(vix_vals[-1], 2), "FRED")

    curva_vals = fetch_fred_series(FRED_SERIES["curva_10_3"])
    if curva_vals:
        update_item_metrics(items, "curva_10_3", round(curva_vals[-1], 2), "FRED")

    paro_vals = fetch_fred_series(FRED_SERIES["paro_eeuu"])
    if paro_vals:
        update_item_metrics(items, "paro_eeuu", round(paro_vals[-1] / 1000.0, 1), "DOL/FRED")

    g7_vals = fetch_fred_series(FRED_SERIES["ciclo_g7"])
    if g7_vals:
        update_item_metrics(items, "ciclo_g7", round(g7_vals[-1], 2), "OCDE/FRED")

    cpi_vals = fetch_fred_series(FRED_SERIES["cpi_us"])
    if len(cpi_vals) >= 13 and cpi_vals[-13] != 0:
        cpi_yoy = round((cpi_vals[-1] / cpi_vals[-13] - 1.0) * 100.0, 1)
        update_item_metrics(items, "inflacion_eeuu", cpi_yoy, "BLS/FRED")

    hicp_ea = fetch_eurostat_hicp_ea_yoy()
    if hicp_ea is not None:
        update_item_metrics(items, "inflacion_eu", hicp_ea, "Eurostat")

    ecb_rate = fetch_ecb_deposit_rate()
    if ecb_rate is not None:
        for row in base.get("countries", []):
            if row and row[0] == "Zona euro":
                row[6] = f"{ecb_rate:.2f}%".replace(".", ",")
                if hicp_ea is not None:
                    row[3] = hicp_ea
                    row[7] = f"{ecb_rate - hicp_ea:+.1f}%".replace(".", ",")
                break

    for ind_id, entry in items.items():
        if "val" in entry and isinstance(entry["val"], (int, float)):
            sc, col = score_and_color(ind_id, float(entry["val"]))
            entry["score"] = sc
            entry["color"] = col

    base["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
    store[month_key] = base

    DATA_PATH.write_text(
        json.dumps(store, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Actualizado {month_key} en {DATA_PATH}")


if __name__ == "__main__":
    main()
