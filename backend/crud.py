from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy.sql import func
import models, schemas, security, tmdb_client
import json

def get_user(db: Session, user_id: int):
    return db.query(models.User).filter(models.User.id == user_id).first()

def get_user_by_email(db: Session, email: str):
    return db.query(models.User).filter(models.User.email == email).first()

def create_user(db: Session, user: schemas.UserCreate):
    hashed_password = security.get_password_hash(user.password)
    db_user = models.User(email=user.email, hashed_password=hashed_password, country=user.country)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def get_subscriptions(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Subscription).offset(skip).limit(limit).all()

def get_user_subscriptions(db: Session, user_id: int, country: str = None):
    query = db.query(models.Subscription).filter(
        models.Subscription.user_id == user_id,
        models.Subscription.is_active == True
    )
    if country:
        query = query.filter(models.Subscription.country == country)
    return query.all()

def create_user_subscription(db: Session, subscription: schemas.SubscriptionCreate, user_id: int):
    # Check for duplicate
    existing_sub = db.query(models.Subscription).filter(
        models.Subscription.user_id == user_id,
        models.Subscription.service_name == subscription.service_name,
        models.Subscription.country == subscription.country
    ).first()
    if existing_sub:
        return existing_sub
        
    db_subscription = models.Subscription(**subscription.dict(), user_id=user_id)
    db.add(db_subscription)
    db.commit()
    db.refresh(db_subscription)
    return db_subscription

def delete_subscription(db: Session, subscription_id: int, user_id: int):
    db_sub = db.query(models.Subscription).filter(models.Subscription.id == subscription_id, models.Subscription.user_id == user_id).first()
    if db_sub:
        db.delete(db_sub)
        db.commit()
    return db_sub

def update_subscription(db: Session, subscription_id: int, subscription: schemas.SubscriptionUpdate, user_id: int):
    db_sub = db.query(models.Subscription).filter(models.Subscription.id == subscription_id, models.Subscription.user_id == user_id).first()
    if db_sub:
        for var, value in subscription.dict(exclude_unset=True).items():
            setattr(db_sub, var, value)
        db.commit()
        db.refresh(db_sub)
    return db_sub

def get_watchlist(db: Session, user_id: int, skip: int = 0, limit: int = 5000):
    return db.query(models.WatchlistItem).filter(models.WatchlistItem.user_id == user_id).offset(skip).limit(limit).all()

import json

def update_interests(db: Session, user_id: int, genre_ids: list, delta: int):
    """Update score for user interests."""
    if not genre_ids:
        return
    
    for genre_id in genre_ids:
        interest = db.query(models.UserInterest).filter(
            models.UserInterest.user_id == user_id,
            models.UserInterest.genre_id == genre_id
        ).first()
        
        if interest:
            interest.score += delta
        else:
            # Only create if positive delta (don't create negative interest for new genre)
            if delta > 0:
                interest = models.UserInterest(user_id=user_id, genre_id=genre_id, score=delta)
                db.add(interest)
    db.commit()

def create_watchlist_item(db: Session, item: schemas.WatchlistItemCreate, user_id: int, skip_availability_fetch: bool = False):
    # Check for duplicate
    existing_item = db.query(models.WatchlistItem).filter(
        models.WatchlistItem.user_id == user_id,
        models.WatchlistItem.tmdb_id == item.tmdb_id
    ).first()
    if existing_item:
        return existing_item

    # Prepare data
    item_data = item.dict()
    raw_genres = item_data.pop('genre_ids', [])
    if isinstance(raw_genres, str):
        try:
            genre_ids_list = json.loads(raw_genres)
        except Exception:
            genre_ids_list = []
    elif isinstance(raw_genres, list):
        genre_ids_list = raw_genres
    else:
        genre_ids_list = []
    
    # ROBUSTNESS CHECK: If any key fields are missing, fetch from TMDB
    needs_fetch = False
    if not genre_ids_list: needs_fetch = True
    if not item_data.get('overview'): needs_fetch = True
    if not item_data.get('poster_path'): needs_fetch = True
    
    # We prioritize fetching if data is thin (e.g. from minimal search results)
    if needs_fetch and not skip_availability_fetch:
        print(f"[create_watchlist_item] Missing metadata for {item.tmdb_id}, enriching from TMDB...")
        try:
            details = tmdb_client.get_details(item.media_type, item.tmdb_id)
            if details:
                # Enrich fields if missing in payload
                if not item_data.get('title'): item_data['title'] = details.get('title') or details.get('name')
                if not item_data.get('overview'): item_data['overview'] = details.get('overview') or ""
                if not item_data.get('poster_path'): item_data['poster_path'] = details.get('poster_path')
                if not item_data.get('vote_average'): item_data['vote_average'] = details.get('vote_average')
                
                # Fetch Genres if missing
                if not genre_ids_list and details.get('genres'):
                    genre_ids_list = [g['id'] for g in details['genres']]
                
                # Grab original_language for anime detection
                if not item_data.get('original_language') and details.get('original_language'):
                    item_data['original_language'] = details['original_language']

                # Populate total seasons/episodes for TV
                if item_data["media_type"] == "tv":
                    item_data["total_seasons"] = details.get("number_of_seasons", 0)
                    item_data["total_episodes"] = details.get("number_of_episodes", 0)
        except Exception as e:
            print(f"[create_watchlist_item] Enrichment failed: {e}")
    # Auto-Detect Streaming Availability (Strict Mode: Only matches User Subscriptions)
    # MOVED OUTSIDE: Runs even if frontend provided basic metadata
    if not item_data.get('available_on') and not skip_availability_fetch:
        try:
            # 1. Get User's Country & Subscriptions
            user = get_user(db, user_id)
            country = user.country if user and user.country else "US" # Default to US if missing
            user_subs = get_user_subscriptions(db, user_id)
            active_services = {sub.service_name.lower() for sub in user_subs}
            
            # 2. Fetch Providers from TMDB
            providers = tmdb_client.get_watch_providers(item.media_type, item.tmdb_id, region=country)
            flatrate = providers.get("flatrate", [])
            
            # 3. Find Intersection (Provider must be in User's Active Subs, using shared provider_utils)
            import provider_utils
            matched_provider = None
            for p in flatrate:
                p_name = p.get("provider_name", "")
                p_id = p.get("provider_id")
                for sub in user_subs:
                    if sub.country and sub.country != country:
                        continue
                    if provider_utils.match_provider_to_service(p_id, p_name, sub.service_name):
                        matched_provider = sub.service_name
                        break
                if matched_provider:
                    break
            
            if matched_provider:
                print(f"[create_watchlist_item] Found active subscription match: {matched_provider} for {item.tmdb_id}")
                item_data['available_on'] = matched_provider
        except Exception as e:
            print(f"[create_watchlist_item] Provider fetch failed: {e}")

    # Store genres as JSON string
    genre_ids_str = json.dumps(genre_ids_list) if genre_ids_list else None
    
    db_item = models.WatchlistItem(**item_data, genre_ids=genre_ids_str, user_id=user_id)
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    
    # Update User Interests (+1 for adding)
    if genre_ids_list:
        update_interests(db, user_id, genre_ids_list, 1)
        
    return db_item

def delete_watchlist_item(db: Session, item_id: int, user_id: int):
    db_item = db.query(models.WatchlistItem).filter(models.WatchlistItem.id == item_id, models.WatchlistItem.user_id == user_id).first()
    if db_item:
        # Decrement interest logic
        if db_item.genre_ids:
            try:
                g_ids = json.loads(db_item.genre_ids)
                update_interests(db, user_id, g_ids, -1)
            except:
                pass
                
        db.delete(db_item)
        db.commit()
    return db_item

def update_watchlist_item_rating(db: Session, item_id: int, user_id: int, rating: int):
    db_item = db.query(models.WatchlistItem).filter(
        models.WatchlistItem.id == item_id, 
        models.WatchlistItem.user_id == user_id
    ).first()
    
    if db_item:
        if db_item.genre_ids:
            old_rating = db_item.user_rating or 0
            diff = rating - old_rating
            
            # Simple Logic: 
            # Rate 5 (New): +3. 
            # Rate 1 (New): -2.
            
            # To handle *changes*, we calculate delta score
            def get_score_impact(r):
                if r >= 9: return 3   # 5 stars (9-10)
                if r >= 7: return 1   # 4 stars (7-8)
                if r <= 2: return -3  # 1 star (1-2)
                if r <= 4: return -1  # 2 stars (3-4)
                return 0              # 3 stars (5-6)
                
            score_change = get_score_impact(rating) - get_score_impact(old_rating)
            
            if score_change != 0:
                try:
                    g_ids = json.loads(db_item.genre_ids)
                    update_interests(db, user_id, g_ids, score_change)
                except:
                    pass

        db_item.user_rating = rating
        db.commit()
        db.refresh(db_item)
        
    return db_item

def get_services(db: Session, country: str = "US"):
    services = db.query(models.Service).filter(
        models.Service.country == country
    ).all()
    if not services:
        services = db.query(models.Service).filter(
            models.Service.country == "US"
        ).all()
    return services

def get_plans(db: Session, service_id: int, country: str = "US"):
    plans = db.query(models.Plan).filter(
        models.Plan.service_id == service_id,
        models.Plan.country == country
    ).all()

    if not plans:
        # Fallback to US plans if country specific plans aren't seeded yet
        us_plans = db.query(models.Plan).filter(
            models.Plan.service_id == service_id,
            models.Plan.country == "US"
        ).all()

        if not us_plans:
            # Secondary fallback to any plans for this service
            us_plans = db.query(models.Plan).filter(
                models.Plan.service_id == service_id
            ).all()

        currency_map = {
            'US': 'USD', 'IN': 'INR', 'GB': 'GBP', 'CA': 'CAD', 'AU': 'AUD',
            'DE': 'EUR', 'FR': 'EUR', 'ES': 'EUR', 'IT': 'EUR', 'NL': 'EUR',
            'JP': 'JPY', 'SG': 'SGD', 'PH': 'PHP', 'NZ': 'NZD', 'BR': 'BRL', 'MX': 'MXN'
        }
        target_currency = currency_map.get(country, "USD")

        # Create temporary objects with target currency for UI rendering
        fallback_plans = []
        for p in us_plans:
            fallback_plans.append(models.Plan(
                id=p.id,
                service_id=p.service_id,
                name=p.name,
                cost=p.cost,
                currency=target_currency,
                country=country,
                billing_cycle=p.billing_cycle
            ))
        return fallback_plans

    return plans

def update_watchlist_item_progress(db: Session, item_id: int, user_id: int, current_season: int, current_episode: int):
    db_item = db.query(models.WatchlistItem).filter(
        models.WatchlistItem.id == item_id,
        models.WatchlistItem.user_id == user_id
    ).first()
    if db_item:
        db_item.current_season = current_season
        db_item.current_episode = current_episode
        db.commit()
        db.refresh(db_item)
    return db_item

def update_user_profile(db: Session, user_id: int, country: str):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user:
        user.country = country
        db.commit()
        db.refresh(user)
    return user

def update_user_preferences(db: Session, user_id: int, preferences: schemas.UserPreferences):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user:
        # Check if already string (from internal logic) or Pydantic model (from API)
        if isinstance(preferences, str):
            user.preferences = preferences
        else:
            user.preferences = preferences.json()
        db.commit()
        db.refresh(user)
    return user

def update_watchlist_item_status(db: Session, item_id: int, user_id: int, status: str):
    db_item = db.query(models.WatchlistItem).filter(
        models.WatchlistItem.id == item_id, 
        models.WatchlistItem.user_id == user_id
    ).first()
    if db_item:
        db_item.status = status
        # If marked watched, sync current_season to total_seasons if it was 0
        if status == "watched" and db_item.media_type == "tv":
            if (db_item.current_season or 0) == 0 and (db_item.total_seasons or 0) > 0:
                db_item.current_season = db_item.total_seasons
        # Auto-follow on watching if user preference enabled (default True)
        if status == "watching" and db_item.media_type == "tv":
            user = db.query(models.User).filter(models.User.id == user_id).first()
            auto_follow = True
            if user and user.preferences:
                try:
                    prefs = json.loads(user.preferences)
                    auto_follow = prefs.get("auto_follow_watching", True)
                except Exception:
                    pass
            if auto_follow:
                db_item.is_followed = True
        db.commit()
        db.refresh(db_item)
    return db_item

def update_watchlist_item_notes(db: Session, item_id: int, user_id: int, notes: str | None):
    db_item = db.query(models.WatchlistItem).filter(
        models.WatchlistItem.id == item_id, 
        models.WatchlistItem.user_id == user_id
    ).first()
    if db_item:
        db_item.notes = notes
        db.commit()
        db.refresh(db_item)
    return db_item

def sync_user_ai_quota_period(db: Session, user: models.User) -> models.User:
    """Reset daily/weekly AI usage count when a new quota period starts (UTC)."""
    if not user or user.ai_quota_policy == "unlimited" or not user.last_ai_usage:
        return user

    now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    last = user.last_ai_usage
    if last.tzinfo:
        last = last.astimezone(timezone.utc).replace(tzinfo=None)

    reset_needed = False
    if user.ai_quota_policy == "daily":
        if last.date() != now_utc.date():
            reset_needed = True
    elif user.ai_quota_policy == "weekly":
        if (now_utc - last).days >= 7:
            reset_needed = True

    if reset_needed and (user.ai_usage_count or 0) != 0:
        user.ai_usage_count = 0
        db.commit()
        db.refresh(user)
    return user


def update_user_ai_usage(db: Session, user_id: int):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user:
        sync_user_ai_quota_period(db, user)
        user.last_ai_usage = func.now()
        user.ai_usage_count = (user.ai_usage_count or 0) + 1
        db.commit()
        db.refresh(user)

def update_user_password(db: Session, user_id: int, new_password: str):
    user = get_user(db, user_id)
    if user:
        hashed_password = security.get_password_hash(new_password)
        user.hashed_password = hashed_password
        db.commit()
        db.refresh(user)
    return user
