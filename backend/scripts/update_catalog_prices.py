import json
import os
import re
import time
from collections import defaultdict

import requests
from dotenv import load_dotenv

current_dir = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.dirname(current_dir)
CATALOG_PATH = os.path.join(current_dir, "catalog.json")

load_dotenv(os.path.join(backend_dir, ".env"))

GEMINI_MODELS = [
    # Search grounding on free tier only has active quota on Gemini 2.5 (1.5K tools / 20 RPD, 10 RPM)
    "gemini-2.5-flash-lite",
]


def _query_gemini_search(prompt: str, api_key: str) -> str | None:
    """Query Gemini REST API with Google Search grounding and 429 backoff."""
    for model_name in GEMINI_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "tools": [{"google_search": {}}],
            "generationConfig": {"temperature": 0.1},
        }
        for attempt in range(2):
            try:
                resp = requests.post(url, json=payload, timeout=50)
                if resp.status_code == 429:
                    if attempt == 0:
                        print(f"[price-sync] {model_name} HTTP 429, waiting 8s before retry...")
                        time.sleep(8)
                        continue
                    print(f"[price-sync] {model_name} HTTP 429, trying fallback model...")
                    break
                if resp.status_code != 200:
                    print(f"[price-sync] {model_name} HTTP {resp.status_code}, trying fallback...")
                    break
                data = resp.json()
                candidates = data.get("candidates", [])
                if not candidates:
                    print(f"[price-sync] {model_name} returned no candidates.")
                    break
                parts = candidates[0].get("content", {}).get("parts", [])
                text = "".join(p.get("text", "") for p in parts).strip()
                if text:
                    return text
                reason = candidates[0].get("finishReason", "UNKNOWN")
                print(f"[price-sync] {model_name} empty text (finishReason={reason}), trying fallback...")
                break
            except requests.RequestException as exc:
                print(f"[price-sync] Request error on {model_name}: {exc}")
                break
    return None


def _parse_json_block(raw_text: str) -> dict | None:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.MULTILINE)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        parsed = json.loads(cleaned[start : end + 1])
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def update_catalog_prices() -> int:
    # Prefer dedicated key if set so weekly cron never shares quota unnecessarily
    api_key = (os.getenv("CATALOG_GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key:
        print("[price-sync] Neither CATALOG_GEMINI_API_KEY nor GEMINI_API_KEY is set; skipping check.")
        return 0

    with open(CATALOG_PATH, "r", encoding="utf-8") as f:
        catalog = json.load(f)

    by_country: dict[str, list[dict]] = defaultdict(list)
    for entry in catalog:
        by_country[entry.get("country", "US")].append(entry)

    countries = list(by_country.keys())
    # 2 countries per batch = 8 weekly calls (under 20 RPD), spaced 8s apart (~7.5 RPM, under 10 RPM)
    batch_size = 2
    updated_count = 0

    for batch_idx in range(0, len(countries), batch_size):
        batch_countries = countries[batch_idx : batch_idx + batch_size]
        summary_payload = []
        for country in batch_countries:
            for e in by_country[country]:
                summary_payload.append({
                    "country": country,
                    "service": e["name"],
                    "plans": [
                        {
                            "name": p["name"],
                            "billing_cycle": p["billing_cycle"],
                            "currency": p["currency"],
                            "current_cost": p["cost"],
                        }
                        for p in e.get("plans", [])
                    ],
                })

        prompt = (
            f"Verify current official subscription plan prices for countries {batch_countries} using web search. "
            "Only include a plan in updates if you find high-confidence current official pricing that differs from current_cost. "
            "If unchanged or unsure, omit that plan.\n\n"
            "Return STRICT JSON ONLY with no prose, shaped like:\n"
            '{"updates": [{"country": "US", "service": "Netflix", "plan_name": "Standard", "billing_cycle": "monthly", "cost": 17.99}]}\n\n'
            f"Catalog to verify:\n{json.dumps(summary_payload)}"
        )

        raw = _query_gemini_search(prompt, api_key)
        if not raw:
            print(f"[price-sync] No response for batch {batch_countries}; keeping existing prices.")
            continue

        parsed = _parse_json_block(raw)
        if not parsed or not isinstance(parsed.get("updates"), list):
            print(f"[price-sync] Could not parse updates for batch {batch_countries}; keeping existing prices.")
            continue

        update_lookup: dict[tuple[str, str, str, str], float] = {}
        for upd in parsed["updates"]:
            ctry = str(upd.get("country", "")).strip().upper()
            svc = str(upd.get("service", "")).strip()
            pname = str(upd.get("plan_name", "")).strip()
            cycle = str(upd.get("billing_cycle", "")).strip().lower()
            try:
                new_cost = float(upd.get("cost"))
            except (TypeError, ValueError):
                continue
            if ctry and svc and pname and cycle and new_cost > 0:
                update_lookup[(ctry, svc.lower(), pname.lower(), cycle)] = round(new_cost, 2)

        for country in batch_countries:
            for entry in by_country[country]:
                svc_lower = entry["name"].lower()
                for plan in entry.get("plans", []):
                    key = (country.upper(), svc_lower, plan["name"].lower(), plan["billing_cycle"].lower())
                    if key not in update_lookup:
                        continue
                    old_cost = float(plan["cost"])
                    new_cost = update_lookup[key]
                    if abs(new_cost - old_cost) <= 1e-4:
                        continue
                    # Sanity guard against hallucinated jumps (>2.5x or <0.4x)
                    if new_cost < old_cost * 0.4 or new_cost > old_cost * 2.5:
                        print(
                            f"[price-sync] Rejected extreme change for {country} {entry['name']} / {plan['name']}: "
                            f"{old_cost} -> {new_cost}"
                        )
                        continue
                    print(
                        f"[price-sync] Updated {country} {entry['name']} / {plan['name']} ({plan['billing_cycle']}): "
                        f"{old_cost} -> {new_cost} {plan['currency']}"
                    )
                    plan["cost"] = new_cost
                    updated_count += 1

        if batch_idx + batch_size < len(countries):
            time.sleep(8.0)

    if updated_count > 0:
        with open(CATALOG_PATH, "w", encoding="utf-8") as f:
            json.dump(catalog, f, indent=2, ensure_ascii=False)
            f.write("\n")

    print(f"[price-sync] Finished check. Plans updated in catalog.json: {updated_count}")
    return updated_count


if __name__ == "__main__":
    update_catalog_prices()
