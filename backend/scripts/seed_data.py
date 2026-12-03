import argparse
import json
import os
import sys

current_dir = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.dirname(current_dir)
sys.path.append(backend_dir)

from database import SessionLocal, engine
import models

CATALOG_PATH = os.path.join(current_dir, "catalog.json")


def load_catalog(path: str = CATALOG_PATH) -> list[dict]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list) or not data:
        raise ValueError(f"Catalog file is empty or invalid: {path}")
    return data


def _build_logo_url(domain: str) -> str | None:
    return f"https://www.google.com/s2/favicons?sz=128&domain={domain}" if domain else None


def seed_data(prune: bool = False) -> None:
    """Upsert services and plans from catalog.json in a single atomic transaction."""
    catalog = load_catalog()
    db = SessionLocal()

    stats = {
        "services_created": 0,
        "services_updated": 0,
        "services_unchanged": 0,
        "plans_created": 0,
        "plans_updated": 0,
        "plans_unchanged": 0,
        "plans_pruned": 0,
    }

    try:
        models.Base.metadata.create_all(bind=engine)

        existing_services = {
            (s.name, s.country): s
            for s in db.query(models.Service).all()
        }
        existing_plans = {
            (p.service_id, p.name, p.billing_cycle): p
            for p in db.query(models.Plan).all()
        }
        seen_plan_keys: set[tuple[int, str, str]] = set()

        for svc_entry in catalog:
            name = svc_entry["name"]
            country = svc_entry.get("country", "US")
            category = svc_entry.get("category", "OTT")
            logo_url = _build_logo_url(svc_entry.get("domain", ""))

            svc_key = (name, country)
            service = existing_services.get(svc_key)

            if service is None:
                service = models.Service(
                    name=name,
                    country=country,
                    logo_url=logo_url,
                    category=category,
                )
                db.add(service)
                db.flush()  # Assign primary key without committing mid-run
                existing_services[svc_key] = service
                stats["services_created"] += 1
            else:
                changed = False
                if logo_url and service.logo_url != logo_url:
                    service.logo_url = logo_url
                    changed = True
                if service.category != category:
                    service.category = category
                    changed = True
                stats["services_updated" if changed else "services_unchanged"] += 1

            for plan_entry in svc_entry.get("plans", []):
                plan_name = plan_entry["name"]
                billing_cycle = plan_entry.get("billing_cycle", "monthly")
                cost = float(plan_entry["cost"])
                currency = plan_entry.get("currency", "USD")
                plan_country = plan_entry.get("country", country)

                plan_key = (service.id, plan_name, billing_cycle)
                seen_plan_keys.add(plan_key)
                plan = existing_plans.get(plan_key)

                if plan is None:
                    plan = models.Plan(
                        service_id=service.id,
                        name=plan_name,
                        cost=cost,
                        currency=currency,
                        billing_cycle=billing_cycle,
                        country=plan_country,
                    )
                    db.add(plan)
                    existing_plans[plan_key] = plan
                    stats["plans_created"] += 1
                else:
                    changed = False
                    if abs(float(plan.cost or 0) - cost) > 1e-4:
                        plan.cost = cost
                        changed = True
                    if plan.currency != currency:
                        plan.currency = currency
                        changed = True
                    if plan.country != plan_country:
                        plan.country = plan_country
                        changed = True
                    stats["plans_updated" if changed else "plans_unchanged"] += 1

        if prune:
            for plan_key, plan in list(existing_plans.items()):
                if plan_key not in seen_plan_keys:
                    db.delete(plan)
                    stats["plans_pruned"] += 1

        db.commit()
        print(
            "Catalog sync complete:",
            f"services(+{stats['services_created']} ~{stats['services_updated']} ={stats['services_unchanged']}),",
            f"plans(+{stats['plans_created']} ~{stats['plans_updated']} ={stats['plans_unchanged']} pruned={stats['plans_pruned']})",
        )
    except Exception as exc:
        db.rollback()
        print(f"Error syncing catalog: {exc}", file=sys.stderr)
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Upsert regional service & plan catalog into the database.")
    parser.add_argument(
        "--prune",
        action="store_true",
        help="Delete plans that are no longer present in catalog.json.",
    )
    args = parser.parse_args()
    seed_data(prune=args.prune)
