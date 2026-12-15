from fastapi import FastAPI, Depends, HTTPException, status, Request, BackgroundTasks, Query, UploadFile, File, Form, Body
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import desc
from datetime import datetime, timedelta
import models, schemas, crud, security, dependencies, provider_utils
from database import SessionLocal, engine
import traceback
import time
from logger import logger # [NEW]

models.Base.metadata.create_all(bind=engine)

from limiter import limiter
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from config import settings
import sqlalchemy

app = FastAPI(title="BingeSensei API", version="1.5.0")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Include Routers
from routers import auth, notifications, radar
app.include_router(auth.router)
app.include_router(notifications.router)
app.include_router(radar.router)

# [NEW] Logging Middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    
    response = await call_next(request)
    
    process_time = (time.time() - start_time) * 1000
    formatted_process_time = "{0:.2f}".format(process_time)
    
    # Log: Method URL Status Time IP
    client_host = request.client.host if request.client else "unknown"
    
    log_msg = f"{request.method} {request.url.path} - {response.status_code} - {formatted_process_time}ms - {client_host}"
    
    if response.status_code >= 500:
        logger.error(log_msg)
    elif response.status_code >= 400:
        logger.warning(log_msg)
    else:
        logger.info(log_msg)
        
    return response

COUNTRY_CURRENCY_MAP = {
    'US': 'USD', 'IN': 'INR', 'GB': 'GBP', 'CA': 'CAD', 'AU': 'AUD',
    'DE': 'EUR', 'FR': 'EUR', 'ES': 'EUR', 'IT': 'EUR', 'NL': 'EUR',
    'JP': 'JPY', 'SG': 'SGD', 'PH': 'PHP', 'NZ': 'NZD', 'BR': 'BRL', 'MX': 'MXN'
}

CURRENCY_TO_USD_RATES = {
    'USD': 1.0,
    'INR': 83.0,
    'GBP': 0.79,
    'EUR': 0.92,
    'CAD': 1.36,
    'AUD': 1.52,
    'JPY': 155.0,
    'SGD': 1.35,
    'PHP': 58.0,
    'NZD': 1.65,
    'BRL': 5.40,
    'MXN': 18.00,
}

def get_country_currency(country: str = "US") -> str:
    return COUNTRY_CURRENCY_MAP.get(country, "USD")

def convert_to_usd(amount: float, currency_or_country: str) -> float:
    if not amount:
        return 0.0
    code = currency_or_country
    if len(code) == 2:
        code = COUNTRY_CURRENCY_MAP.get(code, "USD")
    rate = CURRENCY_TO_USD_RATES.get(code, 1.0)
    return amount / rate

def invalidate_insights_cache(db: Session, user_id: int, include_similar: bool = False, include_dashboard: bool = False):
    """Invalidate cached insights/dashboard recommendations when user subscriptions or preferences change."""
    from sqlalchemy import or_
    query = db.query(models.RecommendationCache).filter(
        models.RecommendationCache.user_id == user_id
    )
    filters = [models.RecommendationCache.category.like("unified_insights_%")]
    if include_similar:
        filters.append(models.RecommendationCache.category.like("similar_%"))
    if include_dashboard:
        filters.append(models.RecommendationCache.category.like("dashboard_%"))
        filters.append(models.RecommendationCache.category.like("trending_%"))
    query = query.filter(or_(*filters))
    query.delete(synchronize_session=False)
    db.commit()

def bg_refresh_recs(user_id: int, force_trending: bool = False):
    try:
        from database import SessionLocal
        import recommendations
        bg_db = SessionLocal()
        try:
            recommendations.refresh_recommendations(bg_db, user_id, force=True, force_trending=force_trending)
        finally:
            bg_db.close()
    except Exception as e:
        print(f"[BG_REFRESH] Error refreshing recommendations for user {user_id}: {e}")

# --- Admin Panel Setup ---
from sqladmin import Admin, ModelView
from sqladmin.authentication import AuthenticationBackend
from starlette.requests import Request
from starlette.responses import RedirectResponse
from models import User, Subscription, WatchlistItem

class AdminAuth(AuthenticationBackend):
    async def login(self, request: Request) -> bool:
        form = await request.form()
        username = form.get("username")
        password = form.get("password")
        
        admin_user = getattr(settings, "ADMIN_USER", "admin")
        admin_pass = getattr(settings, "ADMIN_PASSWORD", "admin123")
        
        if username == admin_user and password == admin_pass:
            request.session.update({"token": "admin_token"})
            return True
        return False

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        return "token" in request.session

authentication_backend = AdminAuth(secret_key=settings.SECRET_KEY)

class UserAdmin(ModelView, model=User):
    column_list = [User.id, User.email, User.ai_access_status, User.ai_allowed, User.country, User.is_active, User.ai_quota_policy, User.ai_request_limit, User.ai_usage_count]
    form_columns = [User.email, User.is_active, User.country, User.ai_allowed, User.ai_access_status, User.ai_quota_policy, User.ai_request_limit, User.ai_usage_count]
    can_create = False
    can_edit = True
    can_delete = True
    icon = "fa-solid fa-user"

class SubscriptionAdmin(ModelView, model=Subscription):
    column_list = [Subscription.service_name, Subscription.cost, Subscription.is_active]
    icon = "fa-solid fa-credit-card"

class WatchlistAdmin(ModelView, model=WatchlistItem):
    column_list = [WatchlistItem.title, WatchlistItem.media_type, WatchlistItem.user_id]
    icon = "fa-solid fa-tv"

admin = Admin(app, engine, authentication_backend=authentication_backend)
admin.add_view(UserAdmin)
admin.add_view(SubscriptionAdmin)
admin.add_view(WatchlistAdmin)
# -------------------------

is_production = getattr(settings, "ENVIRONMENT", "development").lower() == "production"

origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "https://bingesensei.app",
    "https://www.bingesensei.app",
]
if not is_production:
    origins.append("*")

if hasattr(settings, "FRONTEND_URL") and settings.FRONTEND_URL:
    clean_frontend_url = settings.FRONTEND_URL.rstrip("/")
    if clean_frontend_url not in origins:
        origins.append(clean_frontend_url)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    error_msg = "".join(traceback.format_exception(None, exc, exc.__traceback__))
    logger.error(f"Global Exception on {request.method} {request.url.path}: {error_msg}")
    origin = request.headers.get("origin")
    headers = {}
    if origin and (origin in origins or "*" in origins):
        headers["Access-Control-Allow-Origin"] = origin
        headers["Access-Control-Allow-Credentials"] = "true"
        headers["Access-Control-Allow-Methods"] = "*"
        headers["Access-Control-Allow-Headers"] = "*"
    return JSONResponse(
        status_code=500,
        content={"message": "Internal Server Error", "details": str(exc)},
        headers=headers
    )

from starlette.middleware.sessions import SessionMiddleware

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.SECRET_KEY,
    https_only=is_production,
    same_site="lax",
    session_cookie="bingesensei_session"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Startup Auto-Seeder: Ensures Neon PostgreSQL / Production DB has complete 16-country service catalog
@app.on_event("startup")
def auto_seed_catalog_services():
    try:
        db = SessionLocal()
        service_count = db.query(models.Service).count()
        if service_count < 20:
            logger.info("Initializing regional database service catalog (Auto-Seeder)...")
            from scripts.seed_data import seed_data
            seed_data()
        db.close()
    except Exception as e:
        logger.warning(f"Auto-Seeder Note: {e}")

# Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/health", tags=["System"])
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(sqlalchemy.text("SELECT 1"))
        db_status = "healthy"
    except Exception as e:
        logger.error(f"Health check DB error: {e}")
        db_status = "unhealthy"
        
    return {
        "status": "ok" if db_status == "healthy" else "degraded",
        "database": db_status,
        "environment": getattr(settings, "ENVIRONMENT", "development"),
        "timestamp": datetime.utcnow().isoformat()
    }

# ─────────────────────────────────────────────
# PUBLIC ENDPOINTS (no auth required)
# Used by the landing page for unauthenticated visitors
# ─────────────────────────────────────────────

import tmdb_client as tmdb_client_module

GENRE_MAP = {
    "action": "28",
    "comedy": "35",
    "drama": "18",
    "scifi": "878",
    "thriller": "53",
    "anime": "16",  # animation genre, filtered by language on frontend
    "horror": "27",
}

def _format_providers(providers_raw: dict) -> list:
    """Extract flatrate (streaming) providers into a clean list."""
    flatrate = providers_raw.get("flatrate", [])
    return [
        {"name": p.get("provider_name"), "logo": p.get("logo_path")}
        for p in flatrate[:5]
    ]

@app.get("/public/trending")
def public_trending(region: str = "US", genre: str = None):
    """
    Returns top trending movies and TV shows for the landing page.
    - "All" tab: uses TMDB /trending/week (genuinely trending this week)
    - "Anime" tab: uses discover filtered to current season + Japanese language
    - Other genre tabs: uses discover sorted by popularity
    No authentication required.
    """
    from datetime import datetime

    region = region.upper() if region else "US"
    genre_lower = genre.lower() if genre else ""
    genre_id = GENRE_MAP.get(genre_lower) if genre_lower else None

    def _build_item(item, media_type):
        tmdb_id = item.get("id")
        providers_raw = tmdb_client_module.get_watch_providers(media_type, tmdb_id, region=region)
        return {
            "id": tmdb_id,
            "media_type": media_type,
            "title": item.get("title") or item.get("name"),
            "poster_path": item.get("poster_path"),
            "backdrop_path": item.get("backdrop_path"),
            "vote_average": item.get("vote_average"),
            "overview": item.get("overview"),
            "genre_ids": item.get("genre_ids", []),
            "original_language": item.get("original_language"),
            "release_date": item.get("release_date") or item.get("first_air_date"),
            "providers": _format_providers(providers_raw),
        }

    results = []

    if not genre_lower:
        # "All" tab: genuinely trending this week via TMDB /trending endpoint
        for media_type in ["movie", "tv"]:
            data = tmdb_client_module.get_trending(media_type, "week")
            for item in data.get("results", [])[:8]:
                results.append(_build_item(item, media_type))

    elif genre_lower == "anime":
        # Anime: only Japanese animation from the current airing season
        now = datetime.utcnow()
        season_starts = [1, 4, 7, 10]
        season_month = max(m for m in season_starts if m <= now.month)
        season_start_str = datetime(now.year, season_month, 1).strftime("%Y-%m-%d")

        # Currently airing TV anime this season
        tv_data = tmdb_client_module.discover_media(
            "tv",
            sort_by="popularity.desc",
            min_vote_count=20,
            with_genres="16",
            watch_region=region,
            with_original_language="ja",
            extra_params={"first_air_date.gte": season_start_str},
        )
        for item in tv_data.get("results", [])[:10]:
            results.append(_build_item(item, "tv"))

        # Recent anime movies (last 12 months)
        year_ago = datetime(now.year - 1, now.month, 1).strftime("%Y-%m-%d")
        movie_data = tmdb_client_module.discover_media(
            "movie",
            sort_by="popularity.desc",
            min_vote_count=20,
            with_genres="16",
            watch_region=region,
            with_original_language="ja",
            extra_params={"primary_release_date.gte": year_ago},
        )
        for item in movie_data.get("results", [])[:6]:
            results.append(_build_item(item, "movie"))

    else:
        # Other genre tabs: fetch this week's trending, then filter by genre
        # This gives genuinely trending results rather than all-time popular
        for media_type in ["movie", "tv"]:
            trending_data = tmdb_client_module.get_trending(media_type, "week")
            for item in trending_data.get("results", []):
                if genre_id and genre_id not in [str(g) for g in item.get("genre_ids", [])]:
                    continue
                results.append(_build_item(item, media_type))
                if len(results) >= 16:
                    break

        # Fallback: if trending yielded too few for this genre, supplement with discover
        if len(results) < 6:
            for media_type in ["movie", "tv"]:
                data = tmdb_client_module.discover_media(
                    media_type,
                    sort_by="popularity.desc",
                    min_vote_count=300,
                    with_genres=genre_id,
                    watch_region=region,
                )
                for item in data.get("results", [])[:8]:
                    if not any(r["id"] == item.get("id") for r in results):
                        results.append(_build_item(item, media_type))


    results.sort(key=lambda x: x.get("vote_average") or 0, reverse=True)
    return results[:16]



@app.get("/public/search")
def public_search(q: str, region: str = "US"):
    """
    Search for movies and TV shows for the landing page.
    No authentication required.
    """
    if not q or len(q.strip()) < 2:
        return []

    region = region.upper() if region else "US"
    raw = tmdb_client_module.search_multi(q)
    results = []

    # Scan all 20 raw results so that people entries (who have no media_type 'movie'/'tv')
    # don't push popular shows like Daredevil off the visible list
    for item in raw.get("results", [])[:20]:
        media_type = item.get("media_type")
        if media_type not in ["movie", "tv"]:
            continue
        tmdb_id = item.get("id")
        providers_raw = tmdb_client_module.get_watch_providers(media_type, tmdb_id, region=region)
        results.append({
            "id": tmdb_id,
            "media_type": media_type,
            "title": item.get("title") or item.get("name"),
            "poster_path": item.get("poster_path"),
            "backdrop_path": item.get("backdrop_path"),
            "vote_average": item.get("vote_average"),
            "overview": item.get("overview"),
            "genre_ids": item.get("genre_ids", []),
            "original_language": item.get("original_language"),
            "release_date": item.get("release_date") or item.get("first_air_date"),
            "providers": _format_providers(providers_raw),
        })

    return results


def validate_ai_access(db: Session, user: models.User):
    if not user.ai_allowed:
        raise HTTPException(status_code=403, detail="AI access is disabled for your account.")

    if user.ai_quota_policy == "unlimited":
        return

    crud.sync_user_ai_quota_period(db, user)

    current_count = user.ai_usage_count or 0
    limit = user.ai_request_limit if user.ai_request_limit is not None else 2

    if current_count >= limit:
        period = "day" if user.ai_quota_policy == "daily" else "period"
        raise HTTPException(
            status_code=429,
            detail=f"Daily AI refresh limit reached ({limit}/{limit} per {period}). Cached insights remain available, or you can request a higher limit."
        )

@app.on_event("startup")
async def startup_event():
    import os
    import migration # [NEW] Auto-migration
    
    url = os.getenv("DATABASE_URL", "sqlite:///./sql_app.db")
    logger.info(f"🚀 API STARTUP - DB URL: {url}")
    
    # Run Schema Migration (Add missing columns)
    try:
        migration.run_migration()
        logger.info("✅ Schema Migration Completed")
    except Exception as e:
        logger.error(f"❌ Schema Migration Failed: {e}")

    # Auto-seed regional service catalog whenever any country from catalog.json is missing in DB
    try:
        import json
        import os
        import scripts.seed_data as seed_script
        db = SessionLocal()
        try:
            catalog_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts", "catalog.json")
            expected_countries = {"GB"}
            if os.path.exists(catalog_path):
                with open(catalog_path, "r", encoding="utf-8") as f:
                    catalog_entries = json.load(f)
                expected_countries = {
                    p.get("country")
                    for s in catalog_entries
                    for p in s.get("plans", [])
                    if p.get("country")
                } or {"GB"}
            db_countries = {
                row[0] for row in db.query(models.Service.country).distinct().all() if row[0]
            }
            missing_countries = expected_countries - db_countries
            if missing_countries:
                logger.info(f"🌱 Seeding regional catalog for missing countries: {sorted(missing_countries)}")
                seed_script.seed_data()
        finally:
            db.close()
    except Exception as e:
        logger.error(f"❌ Regional Seeding Failed: {e}")

@app.post("/users/", response_model=schemas.User)
def create_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    logger.info(f"👉 Signup Request for: {user.email}") # [MODIFIED]
    db_user = crud.get_user_by_email(db, email=user.email)
    if db_user:
        logger.warning(f"❌ Duplicate Email Found: {user.email} (ID: {db_user.id})") # [MODIFIED]
        raise HTTPException(status_code=400, detail="Email already registered")
    logger.info(f"✅ Creating New User: {user.email}") # [MODIFIED]
    return crud.create_user(db=db, user=user)

@app.post("/token")
async def login_for_access_token(background_tasks: BackgroundTasks, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = crud.get_user_by_email(db, email=form_data.username)
    if not user or not security.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=security.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = security.create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    
    # Trigger background recommendation refresh (smart refresh)
    import recommendations
    background_tasks.add_task(recommendations.refresh_recommendations, SessionLocal(), user.id, force=False)
    
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/users/me/", response_model=schemas.User)
async def read_users_me(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(dependencies.get_current_user)
):
    return crud.sync_user_ai_quota_period(db, current_user)

@app.put("/users/profile", response_model=schemas.User)
def update_profile(
    update: schemas.UserProfileUpdate, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(dependencies.get_current_user)
):
    if update.country:
        crud.update_user_profile(db, user_id=current_user.id, country=update.country)
        
        # Reset budget preference to avoid currency mismatch AND persist old budget
        if current_user.preferences:
             import json
             try:
                 prefs = json.loads(current_user.preferences)
                 
                 # 1. Initialize regional store if needed
                 if "regional_profiles" not in prefs:
                     prefs["regional_profiles"] = {}
                 
                 # 2. Save SNAPSHOT of current profile to OLD country
                 old_country = current_user.country or "US"
                 
                 # Filter out internal keys to avoid recursion or bloating
                 profile_snapshot = {
                     k: v for k, v in prefs.items() 
                     if k not in ["regional_profiles", "regional_budgets", "ai_skip_counts"]
                 }
                 
                 if profile_snapshot:
                     prefs["regional_profiles"][old_country] = profile_snapshot
                 
                 # 3. Check NEW country
                 new_country = update.country
                 
                 # 4. Restore or Clear (NO INHERITANCE)
                 if new_country in prefs["regional_profiles"]:
                     saved_profile = prefs["regional_profiles"][new_country]
                     # Restore all saved fields
                     prefs.update(saved_profile)
                 else:
                     # NEW REGION = CLEAN SLATE
                     # We explicitly clear all preference fields except the regional stores
                     keys_to_keep = ["regional_profiles", "regional_budgets", "ai_skip_counts"]
                     keys_to_clear = [k for k in prefs.keys() if k not in keys_to_keep]
                     
                     for k in keys_to_clear:
                         del prefs[k]
                 
                 # Always align target_currency with the updated region
                 prefs["target_currency"] = COUNTRY_CURRENCY_MAP.get(new_country, "USD")
                 
                 # Clean up legacy keys
                 if "budget" in prefs: del prefs["budget"]
                 if "regional_budgets" in prefs: del prefs["regional_budgets"] 

                 crud.update_user_preferences(db, user_id=current_user.id, preferences=json.dumps(prefs))
                 
             except Exception as e:
                 logger.error(f"Error in preference persistence: {e}")
                 pass

        # 2. Trigger background refresh to populate new cache (Region-keyed now, so no need to clear old)
        background_tasks.add_task(bg_refresh_recs, current_user.id)
    
    if update.preferences:
        crud.update_user_preferences(db, user_id=current_user.id, preferences=update.preferences)
        invalidate_insights_cache(db, current_user.id, include_similar=True)
        background_tasks.add_task(bg_refresh_recs, current_user.id)
        
    # Re-fetch user to ensure we return the latest state without "not persistent" errors
    # (CRUD commits expire the previous session objects)
    updated_user = db.query(models.User).filter(models.User.id == current_user.id).first()
    return updated_user

@app.post("/users/me/access/ai")
async def request_ai_access(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(dependencies.get_current_user)
):
    user = db.query(models.User).filter(models.User.id == current_user.id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.ai_access_status == "rejected" and not user.ai_allowed:
        return {"status": "rejected", "message": "AI access is currently disabled for your account."}

    if user.ai_quota_policy == "unlimited":
        if not user.ai_allowed:
            user.ai_allowed = True
            db.commit()
            db.refresh(user)
        return {"status": "approved", "message": "Your account already has unlimited AI refreshes."}

    if user.ai_access_status == "requested":
        return {"status": "requested", "message": "Higher limit request is already pending approval."}

    user.ai_access_status = "requested"
    db.commit()
    db.refresh(user)
    return {"status": "requested", "message": "Higher limit request submitted. Waiting for approval."}

@app.get("/users/me/stats", response_model=schemas.UserStats)
def read_user_stats(country: str = None, db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    target_country = country if country else (current_user.country or "US")
    subs = db.query(models.Subscription).filter(
        models.Subscription.user_id == current_user.id,
        models.Subscription.is_active == True,
        models.Subscription.country == target_country
    ).all()
    
    def get_monthly_cost(sub):
        cost = sub.cost or 0.0
        if sub.billing_cycle and sub.billing_cycle.lower() == 'yearly':
            return cost / 12
        return cost

    total_cost = sum(get_monthly_cost(sub) for sub in subs) 
    yearly_projection = total_cost * 12
    
    top_service = None
    if subs:
        # Top Sub based on monthly impact
        top_sub = max(subs, key=lambda s: get_monthly_cost(s))
        top_service = schemas.TopService(name=top_sub.service_name, cost=get_monthly_cost(top_sub))
        
    return schemas.UserStats(
        total_cost=total_cost,
        active_subs=len(subs),
        yearly_projection=yearly_projection,
        top_service=top_service
    )

@app.get("/users/me/spending", response_model=list[schemas.SpendingCategory])
def read_user_spending(country: str = None, db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    target_country = country if country else (current_user.country or "US")
    subs = db.query(models.Subscription).filter(
        models.Subscription.user_id == current_user.id,
        models.Subscription.is_active == True,
        models.Subscription.country == target_country
    ).all()
    
    def get_monthly_cost(sub):
        cost = sub.cost or 0.0
        if sub.billing_cycle and sub.billing_cycle.lower() == 'yearly':
            return cost / 12
        return cost

    # Sort by cost descending (monthly)
    sorted_subs = sorted(subs, key=lambda s: get_monthly_cost(s), reverse=True)
    
    # Top 3 + Others
    top_subs = sorted_subs[:3]
    other_subs = sorted_subs[3:]
    
    spending_dist = []
    colors = ['#0070f3', '#7928ca', '#f5a623', '#10b981']
    
    for i, sub in enumerate(top_subs):
        spending_dist.append(schemas.SpendingCategory(
            name=sub.service_name,
            cost=get_monthly_cost(sub),
            color=colors[i % len(colors)]
        ))
        
    if other_subs:
        other_cost = sum(get_monthly_cost(s) for s in other_subs)
        spending_dist.append(schemas.SpendingCategory(
            name='Others',
            cost=other_cost,
            color='#e0e0e0'
        ))
        
    return spending_dist

@app.get("/search")
def search_content(query: str, current_user: models.User = Depends(dependencies.get_current_user)):
    import tmdb_client
    return tmdb_client.search_multi(query)

@app.post("/subscriptions/", response_model=schemas.Subscription)
def create_subscription(subscription: schemas.SubscriptionCreate, background_tasks: BackgroundTasks, db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    # Auto-assign country if not provided
    if not subscription.country:
        subscription.country = current_user.country or "US"
        
    sub = crud.create_user_subscription(db=db, subscription=subscription, user_id=current_user.id)
    
    # Attach logo
    service = db.query(models.Service).filter(
        models.Service.name == sub.service_name,
        (models.Service.country == sub.country) | (models.Service.country == "US")
    ).order_by(models.Service.country == sub.country).first()
    if service:
        sub.logo_url = service.logo_url

    invalidate_insights_cache(db, current_user.id, include_dashboard=True)
    background_tasks.add_task(bg_refresh_recs, current_user.id, True)
    
    return sub

@app.get("/subscriptions/", response_model=list[schemas.Subscription])
def read_subscriptions(country: str = None, skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    # Default to user's country if not specified
    target_country = country if country else (current_user.country or "US")
    
    subs = crud.get_user_subscriptions(db, user_id=current_user.id, country=target_country)
    
    # Attach logos
    for sub in subs:
        # Use desc() to prioritize True (Match) over False
        service = db.query(models.Service).filter(
            models.Service.name == sub.service_name,
            (models.Service.country == sub.country) | (models.Service.country == "US")
        ).order_by(desc(models.Service.country == sub.country)).first()
        if service:
            sub.logo_url = service.logo_url
    return subs

@app.delete("/subscriptions/{subscription_id}", response_model=schemas.Subscription)
def delete_subscription(subscription_id: int, background_tasks: BackgroundTasks, db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    db_sub = crud.delete_subscription(db, subscription_id=subscription_id, user_id=current_user.id)
    if db_sub is None:
        raise HTTPException(status_code=404, detail="Subscription not found")

    invalidate_insights_cache(db, current_user.id, include_dashboard=True)
    background_tasks.add_task(bg_refresh_recs, current_user.id, True)
    
    return db_sub

@app.put("/subscriptions/{subscription_id}", response_model=schemas.Subscription)
def update_subscription(subscription_id: int, subscription: schemas.SubscriptionUpdate, background_tasks: BackgroundTasks, db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    db_sub = crud.update_subscription(db, subscription_id=subscription_id, subscription=subscription, user_id=current_user.id)
    if db_sub is None:
        raise HTTPException(status_code=404, detail="Subscription not found")

    invalidate_insights_cache(db, current_user.id, include_dashboard=True)
    background_tasks.add_task(bg_refresh_recs, current_user.id, True)
    
    return db_sub

@app.post("/watchlist/", response_model=schemas.WatchlistItem)
def add_to_watchlist(
    item: schemas.WatchlistItemCreate, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(dependencies.get_current_user)
):
    new_item = crud.create_watchlist_item(db=db, item=item, user_id=current_user.id)
    
    # Trigger recommendation refresh to update "Unused Subs" and "Watch Now"
    background_tasks.add_task(bg_refresh_recs, current_user.id)
    
    return new_item

@app.get("/watchlist/", response_model=list[schemas.WatchlistItem])
def read_watchlist(skip: int = 0, limit: int = 5000, db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):

    # Optimized: Return raw list immediately. Enrichment happens via separate endpoint.
    return crud.get_watchlist(db, user_id=current_user.id, skip=skip, limit=limit)

# --- WATCHLIST IMPORT & EXPORT ENDPOINTS ---

@app.get("/watchlist/export")
def export_watchlist(
    format: str = Query("json"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(dependencies.get_current_user)
):
    import io, csv, json
    items = crud.get_watchlist(db, user_id=current_user.id, limit=5000)
    
    if format == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Title", "Media Type", "TMDB ID", "Status", "User Rating", "Current Season", "Current Episode", "Total Seasons", "Total Episodes", "Notes"])
        for item in items:
            writer.writerow([
                item.title, item.media_type, item.tmdb_id, item.status, 
                item.user_rating or "", item.current_season, item.current_episode, 
                item.total_seasons, item.total_episodes, item.notes or ""
            ])
        output.seek(0)
        return StreamingResponse(
            io.BytesIO(output.getvalue().encode('utf-8')),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=bingesensei_watchlist.csv"}
        )
    else:
        export_data = []
        for item in items:
            export_data.append({
                "tmdb_id": item.tmdb_id,
                "title": item.title,
                "media_type": item.media_type,
                "poster_path": item.poster_path,
                "status": item.status,
                "user_rating": item.user_rating,
                "current_season": item.current_season,
                "current_episode": item.current_episode,
                "total_seasons": item.total_seasons,
                "total_episodes": item.total_episodes,
                "notes": item.notes,
                "added_at": item.added_at.isoformat() if item.added_at else None
            })
        return StreamingResponse(
            io.BytesIO(json.dumps(export_data, indent=2).encode('utf-8')),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=bingesensei_watchlist.json"}
        )

@app.post("/watchlist/import/parse")
async def parse_import_file(
    file: UploadFile = File(...),
    source_type: str = Form("auto")
):
    import import_export, json, gzip, zipfile, io
    contents = await file.read()
    filename = file.filename.lower() if file.filename else ""

    # Decompress gzip files (.gz / .xml.gz / b'\x1f\x8b' header)
    if filename.endswith(".gz") or contents.startswith(b'\x1f\x8b'):
        try:
            contents = gzip.decompress(contents)
        except Exception as e:
            print(f"[parse_import_file] Error decompressing gzip: {e}")

    # Extract zip archives (.zip / Letterboxd export)
    contents_str = ""
    zip_parsed_items = []

    if filename.endswith(".zip") or contents.startswith(b'PK\x03\x04'):
        try:
            with zipfile.ZipFile(io.BytesIO(contents)) as z:
                zip_files = z.namelist()
                all_zip_map = {}

                # Letterboxd Zip Archive Parsing Order
                # 1. watchlist.csv (default_status = plan_to_watch)
                # 2. watched.csv (default_status = watched)
                # 3. ratings.csv (default_status = watched + user_rating)
                file_status_mapping = [
                    ("watchlist.csv", "plan_to_watch"),
                    ("watched.csv", "watched"),
                    ("ratings.csv", "watched")
                ]

                found_any = False
                for target_name, def_status in file_status_mapping:
                    matched = [f for f in zip_files if f.lower().endswith(target_name)]
                    if matched:
                        found_any = True
                        c_str = z.read(matched[0]).decode('utf-8', errors='ignore')
                        c_items = import_export.parse_letterboxd_csv(c_str, default_status=def_status)
                        for item in c_items:
                            key = f"{item['title'].lower()}_{item.get('year', '')}"
                            if key not in all_zip_map:
                                all_zip_map[key] = item
                            else:
                                if item.get('user_rating'):
                                    all_zip_map[key]['user_rating'] = item['user_rating']
                                    all_zip_map[key]['status'] = 'watched'
                                if item.get('status') == 'watched':
                                    all_zip_map[key]['status'] = 'watched'

                if not found_any:
                    # Fallback to any .csv in zip
                    csv_files = [f for f in zip_files if f.lower().endswith(".csv")]
                    if csv_files:
                        c_str = z.read(csv_files[0]).decode('utf-8', errors='ignore')
                        zip_parsed_items = import_export.parse_letterboxd_csv(c_str)
                else:
                    zip_parsed_items = list(all_zip_map.values())
        except Exception as e:
            print(f"[parse_import_file] Error reading zip archive: {e}")
    else:
        contents_str = contents.decode('utf-8', errors='ignore')

    parsed_items = zip_parsed_items
    
    if not parsed_items:
        if source_type == "imdb" or ("Const" in contents_str and "Title" in contents_str):
            parsed_items = import_export.parse_imdb_csv(contents_str)
            if not parsed_items:
                parsed_items = import_export.parse_letterboxd_csv(contents_str)
        elif source_type == "letterboxd" or ("Letterboxd URI" in contents_str or ("Date" in contents_str and "Name" in contents_str)):
            def_stat = "watched" if ("watched" in filename or "ratings" in filename) else "plan_to_watch"
            parsed_items = import_export.parse_letterboxd_csv(contents_str, default_status=def_stat)
        elif source_type == "mal" or "<anime>" in contents_str or "<myanimelist>" in contents_str or filename.endswith(".xml") or filename.endswith(".gz"):
            parsed_items = import_export.parse_mal_xml(contents_str)
    elif filename.endswith(".json") or contents_str.strip().startswith("[") or contents_str.strip().startswith("{"):
        try:
            raw_json = json.loads(contents_str)
            if isinstance(raw_json, list):
                parsed_items = raw_json
            elif isinstance(raw_json, dict) and "items" in raw_json:
                parsed_items = raw_json["items"]
        except Exception:
            pass

    # Fallback auto detection if parsed_items is still empty
    if not parsed_items:
        if "<anime>" in contents_str or "<myanimelist>" in contents_str:
            parsed_items = import_export.parse_mal_xml(contents_str)
        elif "Const" in contents_str or "IMDb" in contents_str:
            parsed_items = import_export.parse_imdb_csv(contents_str)
        elif "Letterboxd" in contents_str or "Name" in contents_str:
            parsed_items = import_export.parse_letterboxd_csv(contents_str)
            
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = [executor.submit(import_export.resolve_item_to_tmdb, item) for item in parsed_items[:2000]]
        resolved_results = [f.result() for f in futures if f.result()]
            
    deduped = import_export.deduplicate_resolved_items(resolved_results)
    return {"total_found": len(parsed_items), "resolved_items": deduped}

@app.post("/watchlist/import/anilist")
def parse_anilist_import(username: str = Form(...)):
    import import_export
    from concurrent.futures import ThreadPoolExecutor
    items = import_export.fetch_anilist_user_list(username)
    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = [executor.submit(import_export.resolve_item_to_tmdb, item) for item in items[:2000]]
        resolved_results = [f.result() for f in futures if f.result()]
            
    deduped = import_export.deduplicate_resolved_items(resolved_results)
    return {"total_found": len(items), "resolved_items": deduped}

def run_bg_refresh(user_id: int):
    bg_db = SessionLocal()
    try:
        import recommendations
        recommendations.refresh_recommendations(bg_db, user_id, force=True)
    except Exception as e:
        print(f"[BG_REFRESH] Error in background recommendations refresh: {e}")
    finally:
        bg_db.close()

@app.post("/watchlist/import/confirm")
def confirm_import_items(
    items: list[schemas.WatchlistItemCreate],
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(dependencies.get_current_user)
):
    imported_count = 0
    skipped_count = 0
    
    # Single bulk query for existing items to prevent 500 DB queries and pool exhaustion
    existing_tmdb_ids = set(
        r[0] for r in db.query(models.WatchlistItem.tmdb_id)
        .filter(models.WatchlistItem.user_id == current_user.id).all()
    )
    
    for item in items:
        if item.tmdb_id in existing_tmdb_ids:
            skipped_count += 1
            continue
            
        crud.create_watchlist_item(db=db, item=item, user_id=current_user.id, skip_availability_fetch=True)
        existing_tmdb_ids.add(item.tmdb_id)
        imported_count += 1
        
    background_tasks.add_task(run_bg_refresh, current_user.id)
    
    return {"imported": imported_count, "skipped": skipped_count}

@app.post("/watchlist/availability")
def check_watch_availability(item_ids: list[int], background_tasks: BackgroundTasks, db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    import tmdb_client
    
    subs = db.query(models.Subscription).filter(
        models.Subscription.user_id == current_user.id,
        models.Subscription.is_active == True,
        models.Subscription.category == 'OTT',
        models.Subscription.country == (current_user.country or "US")
    ).all()
    
    availability_map = {}
    
    # Fetch actual watchlist items from the provided IDs
    items = db.query(models.WatchlistItem).filter(
        models.WatchlistItem.id.in_(item_ids),
        models.WatchlistItem.user_id == current_user.id
    ).all()
    
    import concurrent.futures
    import time
    
    start_time = time.time()
    
    def check_item(item):
        try:
            providers = tmdb_client.get_watch_providers(item.media_type, item.tmdb_id, region=current_user.country or "US")
            matched_sub = None
            
            if "flatrate" in providers:
                for p in providers["flatrate"]:
                    p_name = p.get("provider_name", "")
                    p_id = p.get("provider_id")
                    
                    for sub in subs:
                        if provider_utils.match_provider_to_service(p_id, p_name, sub.service_name):
                            matched_sub = sub.service_name
                            break
                    if matched_sub:
                        break
            
            if matched_sub:
                return item.tmdb_id, matched_sub
        except Exception as e:
            print(f"Availability check failed for {item.tmdb_id}: {e}")
        return None, None

    # Parallel Execution (Optimization)
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(check_item, items))
    
    # Batch Update DB
    updates = 0
    for tmdb_id, matched_sub in results:
        if tmdb_id and matched_sub:
            availability_map[tmdb_id] = matched_sub
            # Find item and update
            for item in items:
                if item.tmdb_id == tmdb_id:
                    if item.available_on != matched_sub:
                         item.available_on = matched_sub
                         updates += 1
                    break
    
    if updates > 0:
        print(f"DEBUG: Persisting {updates} badge updates to DB")
        db.commit()
            
    print(f"DEBUG: Availability check took {time.time() - start_time:.2f}s for {len(items)} items")
            
    # Trigger refresh since availability changed (affecting "Unused Subs")
    background_tasks.add_task(bg_refresh_recs, current_user.id)
    
    return availability_map

@app.delete("/watchlist/{item_id}", response_model=schemas.WatchlistItem)
def delete_watchlist_item(
    item_id: int, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(dependencies.get_current_user)
):
    db_item = crud.delete_watchlist_item(db, item_id=item_id, user_id=current_user.id)
    if db_item is None:
        raise HTTPException(status_code=404, detail="Item not found")
        
    # Trigger refresh
    background_tasks.add_task(bg_refresh_recs, current_user.id)
    
    return db_item

@app.put("/watchlist/{item_id}", response_model=schemas.WatchlistItem)
def update_watchlist_item_generic(
    item_id: int, 
    payload: dict = Body(...),
    background_tasks: BackgroundTasks = None,
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(dependencies.get_current_user)
):
    status_val = payload.get("status")
    rating_val = payload.get("rating")
    notes_val = payload.get("notes")
    db_item = None
    if status_val is not None:
        db_item = crud.update_watchlist_item_status(db, item_id=item_id, user_id=current_user.id, status=status_val)
    if rating_val is not None:
        db_item = crud.update_watchlist_item_rating(db, item_id=item_id, user_id=current_user.id, rating=int(rating_val))
    if notes_val is not None:
        db_item = crud.update_watchlist_item_notes(db, item_id=item_id, user_id=current_user.id, notes=notes_val)
    if db_item is None:
        db_item = db.query(models.WatchlistItem).filter(
            models.WatchlistItem.id == item_id,
            models.WatchlistItem.user_id == current_user.id
        ).first()
        if db_item is None:
            raise HTTPException(status_code=404, detail="Item not found")
    if background_tasks:
        background_tasks.add_task(bg_refresh_recs, current_user.id)
    return db_item

@app.put("/watchlist/{item_id}/status", response_model=schemas.WatchlistItem)
def update_watchlist_status(
    item_id: int, 
    status: str, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(dependencies.get_current_user)
):
    db_item = crud.update_watchlist_item_status(db, item_id=item_id, user_id=current_user.id, status=status)
    if db_item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    background_tasks.add_task(bg_refresh_recs, current_user.id)
    return db_item

@app.put("/watchlist/{item_id}/rating", response_model=schemas.WatchlistItem)
def update_watchlist_rating(
    item_id: int, 
    update: schemas.WatchlistRatingUpdate, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(dependencies.get_current_user)
):
    db_item = crud.update_watchlist_item_rating(db, item_id=item_id, user_id=current_user.id, rating=update.rating)
    if db_item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    background_tasks.add_task(bg_refresh_recs, current_user.id)
    return db_item

@app.put("/watchlist/{item_id}/notes", response_model=schemas.WatchlistItem)
def update_watchlist_notes(
    item_id: int, 
    update: schemas.WatchlistNoteUpdate, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(dependencies.get_current_user)
):
    db_item = crud.update_watchlist_item_notes(db, item_id=item_id, user_id=current_user.id, notes=update.notes)
    if db_item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    background_tasks.add_task(bg_refresh_recs, current_user.id)
    return db_item

@app.put("/watchlist/{item_id}/progress", response_model=schemas.WatchlistItem)
def update_watchlist_progress(
    item_id: int, 
    update: schemas.WatchlistProgressUpdate, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(dependencies.get_current_user)
):
    db_item = crud.update_watchlist_item_progress(
        db, 
        item_id=item_id, 
        user_id=current_user.id, 
        current_season=update.current_season, 
        current_episode=update.current_episode
    )
    if db_item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    background_tasks.add_task(bg_refresh_recs, current_user.id)
    return db_item

@app.get("/recommendations")
def get_recommendations(db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    """Legacy endpoint - returns fast recommendations only to avoid breaking changes"""
    import recommendations
    return recommendations.get_dashboard_recommendations(db, user_id=current_user.id)

@app.get("/recommendations/dashboard")
def get_dashboard_recommendations(db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    import recommendations
    return recommendations.get_dashboard_recommendations(db, user_id=current_user.id)

@app.get("/recommendations/similar")
def get_similar_recommendations(force_refresh: bool = False, db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    import recommendations
    return recommendations.get_similar_content(db, user_id=current_user.id, force_refresh=force_refresh)

@app.post("/recommendations/refresh")
def refresh_recommendations_endpoint(type: str = None, force_trending: bool = False, db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    """Force refresh recommendations. Preserves 24h Trending cache unless force_trending=True."""
    import recommendations
    recommendations.refresh_recommendations(db, user_id=current_user.id, force=True, force_trending=force_trending, category=type)
    return {"message": "Recommendations refreshed"}






def _find_matching_sub(service_name: str, subs: list):
    """Match a strategy/provider service name against the user's active country subscriptions."""
    if not service_name or not subs:
        return None
    import re
    def _clean(s: str) -> str:
        return re.sub(r'[^a-z0-9]', '', (s or "").lower())

    target_clean = _clean(service_name)
    if not target_clean:
        return None

    for sub in subs:
        if _clean(sub.service_name) == target_clean:
            return sub
    for sub in subs:
        sub_clean = _clean(sub.service_name)
        if sub_clean and (target_clean in sub_clean or sub_clean in target_clean):
            return sub
    for sub in subs:
        if provider_utils.match_provider_to_service(None, service_name, sub.service_name):
            return sub
    return None


def enrich_strategy_items(strategy_list: list, user_subscriptions: list, default_currency: str | None = None) -> list:
    """
    Robustly validates and aligns strategy items ('Cancel', 'Add', 'Replace', 'Switch Plan')
    against active regional subscriptions, normalizes billing cycle/currency, and deduplicates per service.
    """
    if not strategy_list:
        return []

    import re
    def _clean(s: str) -> str:
        return re.sub(r'[^a-z0-9]', '', (s or "").lower())

    subs = user_subscriptions or []
    valid_strategies = []
    seen_active_keys: set[str] = set()
    seen_target_keys: set[str] = set()

    for raw_strat in strategy_list:
        strat = dict(raw_strat)
        raw_action = (strat.get("action") or "").strip().lower()
        if raw_action == "cancel":
            action = "Cancel"
        elif raw_action == "add":
            action = "Add"
        elif raw_action == "replace":
            action = "Replace"
        elif raw_action in ("switch plan", "switch", "downgrade", "optimize"):
            action = "Switch Plan"
        else:
            continue

        strat["action"] = action
        service_name = (strat.get("service") or "").strip()
        replace_with = (strat.get("replace_with") or "").strip() or None

        # Support "Old Service -> New Service" fallback if replace_with was embedded in service
        if action == "Replace" and not replace_with and "->" in service_name:
            parts = [p.strip() for p in service_name.split("->", 1)]
            if len(parts) == 2 and parts[0] and parts[1]:
                service_name, replace_with = parts[0], parts[1]

        if not _clean(service_name):
            continue

        matched_sub = _find_matching_sub(service_name, subs)

        if action in ("Cancel", "Replace", "Switch Plan") and not matched_sub:
            continue
        if action == "Add" and matched_sub:
            continue

        if action == "Replace":
            if not replace_with or _find_matching_sub(replace_with, subs):
                continue
            canon_new = provider_utils.canonicalize_provider_name(replace_with)
            if _clean(canon_new) == _clean(matched_sub.service_name):
                continue
            strat["replace_with"] = canon_new
            new_key = _clean(canon_new)
            if new_key in seen_target_keys:
                continue
            seen_target_keys.add(new_key)

        if matched_sub:
            active_key = _clean(matched_sub.service_name)
            if active_key in seen_active_keys:
                continue
            seen_active_keys.add(active_key)
            strat["service"] = matched_sub.service_name
            sub_billing = (matched_sub.billing_cycle or "").lower()
            is_yearly = "year" in sub_billing or "annual" in sub_billing
            strat["currency"] = getattr(matched_sub, "currency", None) or default_currency
            if action == "Cancel":
                strat["billing_cycle"] = "yearly" if is_yearly else "monthly"
                if matched_sub.cost:
                    strat["savings"] = matched_sub.cost
                if is_yearly and strat.get("reason") and matched_sub.cost:
                    cost_str = str(int(matched_sub.cost)) if float(matched_sub.cost).is_integer() else str(matched_sub.cost)
                    strat["reason"] = re.sub(
                        rf'(\b{re.escape(cost_str)}(?:\.0+)?\s*)(?:per\s+month|/mo\b|monthly)',
                        r'\1annual',
                        strat["reason"],
                        flags=re.IGNORECASE,
                    )
            else:
                req_cyc = (strat.get("billing_cycle") or "monthly").lower()
                strat["billing_cycle"] = "yearly" if ("year" in req_cyc or "annual" in req_cyc) else "monthly"
                try:
                    sav_val = float(strat.get("savings") or 0.0)
                    strat["savings"] = round(sav_val, 2) if sav_val > 0 else None
                except (TypeError, ValueError):
                    strat["savings"] = None
                try:
                    est_val = float(strat.get("estimated_cost") or 0.0)
                    strat["estimated_cost"] = round(est_val, 2) if est_val > 0 else None
                except (TypeError, ValueError):
                    strat["estimated_cost"] = None
        else:
            target_key = _clean(provider_utils.canonicalize_provider_name(service_name))
            if target_key in seen_target_keys:
                continue
            seen_target_keys.add(target_key)
            strat["service"] = provider_utils.canonicalize_provider_name(service_name)
            strat["currency"] = strat.get("currency") or default_currency
            try:
                est_val = float(strat.get("estimated_cost") or 0.0)
                strat["estimated_cost"] = round(est_val, 2) if est_val > 0 else None
            except (TypeError, ValueError):
                strat["estimated_cost"] = None

        valid_strategies.append(strat)

    return valid_strategies


def _build_strategy_plan_context(
    db: Session,
    subs: list,
    coverage_report: dict,
    country: str,
    currency: str,
    preferences: dict,
) -> dict:
    """Build rich active-service value metrics, DB plan options, and deterministic swap/plan signals."""
    all_ott_services = db.query(models.Service).filter(models.Service.category == "OTT").all()
    country_services = [s for s in all_ott_services if s.country == country]
    services_for_lookup = country_services or [s for s in all_ott_services if s.country == "US"]
    regional_ott_names = sorted({s.name for s in country_services}) if country_services else sorted({s.name for s in all_ott_services if s.country == country})

    svc_ids = [s.id for s in services_for_lookup]
    plans_by_svc_id: dict[int, list[dict]] = {}
    if svc_ids:
        db_plans = db.query(models.Plan).filter(
            models.Plan.service_id.in_(svc_ids),
            models.Plan.country == country,
        ).all()
        if not db_plans:
            db_plans = db.query(models.Plan).filter(models.Plan.service_id.in_(svc_ids)).all()
        for p in db_plans:
            is_yearly = bool(p.billing_cycle and "year" in p.billing_cycle.lower())
            monthly_eq = round(p.cost / 12, 2) if is_yearly else round(p.cost, 2)
            plans_by_svc_id.setdefault(p.service_id, []).append({
                "name": p.name,
                "cost": p.cost,
                "currency": p.currency or currency,
                "billing_cycle": p.billing_cycle or "monthly",
                "monthly_equiv": monthly_eq,
            })

    def _find_catalog_plans(service_name: str) -> list[dict]:
        matches = [
            s for s in all_ott_services
            if provider_utils.match_provider_to_service(None, service_name, s.name)
        ]
        matches.sort(key=lambda s: (s.country == country, s.country == "US"), reverse=True)
        for m in matches:
            p_list = plans_by_svc_id.get(m.id)
            if p_list:
                return sorted(p_list, key=lambda x: x["monthly_equiv"])
            p_direct = db.query(models.Plan).filter(
                models.Plan.service_id == m.id,
                models.Plan.country == country,
            ).all()
            if p_direct:
                return sorted(
                    [
                        {
                            "name": p.name,
                            "cost": p.cost,
                            "currency": p.currency or currency,
                            "billing_cycle": p.billing_cycle or "monthly",
                            "monthly_equiv": round(p.cost / 12, 2) if (p.billing_cycle and "year" in p.billing_cycle.lower()) else round(p.cost, 2),
                        }
                        for p in p_direct
                    ],
                    key=lambda x: x["monthly_equiv"],
                )
        return []

    sub_by_name = {s.service_name: s for s in subs}
    active_queue = coverage_report.get("_active_queue_counts", {})
    active_services_detail = []
    plan_downgrade_candidates = []
    mixed_currency = any((s.currency and s.currency != currency) for s in subs)

    for svc_metric in coverage_report.get("services") or []:
        name = svc_metric["name"]
        sub_obj = sub_by_name.get(name)
        sub_currency = (sub_obj.currency if sub_obj and sub_obj.currency else currency)
        q_info = active_queue.get(name, {})
        monthly_cost = svc_metric.get("monthly_cost")
        if monthly_cost is None:
            raw_c = svc_metric.get("cost") or 0.0
            cyc = (svc_metric.get("billing_cycle") or "").lower()
            monthly_cost = round(raw_c / 12, 2) if "year" in cyc else round(raw_c, 2)

        available_plans = _find_catalog_plans(name)
        active_entry = {
            "name": name,
            "cost": svc_metric.get("cost") or 0.0,
            "monthly_cost": monthly_cost,
            "currency": sub_currency,
            "billing_cycle": svc_metric.get("billing_cycle") or "monthly",
            "billing_status": svc_metric.get("billing_status") or "active",
            "days_until_renewal": svc_metric.get("days_until_renewal"),
            "active_unwatched_count": q_info.get("active_unwatched_count", 0),
            "total_covered": svc_metric.get("total_covered", 0),
            "total_hours": svc_metric.get("total_hours", 0.0),
            "value_score": svc_metric.get("value_score", 0),
            "cost_per_hour": svc_metric.get("cost_per_hour"),
            "cost_per_title": svc_metric.get("cost_per_title"),
            "available_plans": available_plans[:4],
        }
        active_services_detail.append(active_entry)

        # Detect cheaper DB tier or annual billing savings in matching currency
        matching_currency_plans = [p for p in available_plans if p["currency"] == sub_currency]
        if matching_currency_plans and monthly_cost > 0:
            cheapest = matching_currency_plans[0]
            if cheapest["monthly_equiv"] < monthly_cost * 0.85:
                plan_downgrade_candidates.append({
                    "service": name,
                    "current_monthly": monthly_cost,
                    "currency": sub_currency,
                    "target_plan": cheapest["name"],
                    "target_cost": cheapest["cost"],
                    "target_billing": cheapest["billing_cycle"],
                    "target_monthly_equiv": cheapest["monthly_equiv"],
                    "monthly_savings": round(monthly_cost - cheapest["monthly_equiv"], 2),
                })

    top_unsub = coverage_report.get("suggested_services") or []
    value_swap_candidates = []
    for act in active_services_detail:
        if act["value_score"] >= 55 and act["active_unwatched_count"] >= 2:
            continue
        for sugg in top_unsub[:5]:
            if sugg.get("value_score", 0) < act["value_score"] + 15:
                continue
            if sugg.get("count", 0) <= act["active_unwatched_count"]:
                continue
            cp = sugg.get("cheapest_plan") or {}
            cp_currency = cp.get("currency") or currency
            if cp_currency != act["currency"]:
                continue
            cp_cost = cp.get("cost") or 0.0
            cp_cyc = (cp.get("billing_cycle") or "").lower()
            cp_monthly = round(cp_cost / 12, 2) if "year" in cp_cyc else round(cp_cost, 2)
            # Flag swap when replacement either costs less/similar or delivers strong catalog upgrade
            if cp_monthly <= 0 or cp_monthly <= act["monthly_cost"] * 1.15 or act["active_unwatched_count"] == 0:
                net_savings = round(act["monthly_cost"] - cp_monthly, 2) if cp_monthly > 0 else act["monthly_cost"]
                value_swap_candidates.append({
                    "replace_service": act["name"],
                    "replace_monthly": act["monthly_cost"],
                    "replace_value_score": act["value_score"],
                    "replace_unwatched": act["active_unwatched_count"],
                    "with_service": sugg["name"],
                    "with_monthly": cp_monthly,
                    "with_value_score": sugg.get("value_score", 0),
                    "with_unwatched": sugg.get("count", 0),
                    "with_hours": sugg.get("est_hours", 0.0),
                    "net_monthly_savings": net_savings,
                    "currency": act["currency"],
                })
                break

    regional_catalog_plans = {}
    for s_name in regional_ott_names:
        plans = _find_catalog_plans(s_name)
        if plans:
            regional_catalog_plans[s_name] = plans[0]

    target_budget = preferences.get("target_budget")
    target_currency = preferences.get("target_currency") or currency

    return {
        "total_monthly_cost": coverage_report["summary"]["total_monthly_cost"],
        "currency": currency,
        "mixed_currency": mixed_currency,
        "target_budget": target_budget,
        "target_currency": target_currency,
        "active_sub_coverage": active_queue,
        "active_services_detail": active_services_detail,
        "top_unsubscribed_services": top_unsub,
        "value_swap_candidates": value_swap_candidates[:3],
        "plan_downgrade_candidates": plan_downgrade_candidates[:3],
        "regional_ott_names": regional_ott_names,
        "regional_catalog_plans": regional_catalog_plans,
    }


@app.post("/recommendations/insights", response_model=schemas.AIUnifiedResponse)

def get_unified_insights(
    force_refresh: bool = False,
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(dependencies.get_current_user)
):
    """Generate comprehensive AI insights (Picks, Strategy, Gaps)"""
    import ai_client
    import crud
    import json
    
    # Check cache first for instant load without burning daily quota
    import recommendations
    country = current_user.country or "US"
    currency = get_country_currency(country)
    user_country_subs = [s for s in current_user.subscriptions if s.is_active and s.country == country and s.category == 'OTT']
    def _filter_cached_watchlist(payload: dict) -> dict:
        wl_items = db.query(models.WatchlistItem.tmdb_id, models.WatchlistItem.title).filter(
            models.WatchlistItem.user_id == current_user.id
        ).all()
        wl_ids = {item.tmdb_id for item in wl_items if item.tmdb_id}
        wl_titles = {ai_client._norm_title_key(item.title) for item in wl_items if item.title}
        wl_titles.discard("")

        def _is_not_in_watchlist(entry: dict) -> bool:
            tid = entry.get("tmdb_id")
            if not tid or tid == 0 or not entry.get("poster_path"):
                return False
            if tid in wl_ids:
                return False
            norm_t = ai_client._norm_title_key(entry.get("title") or "")
            if norm_t and norm_t in wl_titles:
                return False
            return True

        payload["picks"] = [p for p in (payload.get("picks") or []) if _is_not_in_watchlist(p)]
        payload["gaps"] = [g for g in (payload.get("gaps") or []) if _is_not_in_watchlist(g)]
        return payload

    if not force_refresh:
        cache_key = f"unified_insights_{country}"
        cached = recommendations.get_cached_data_with_ttl(db, user_id=current_user.id, category=cache_key, ttl_hours=168)

        if cached and (cached.get('picks') or cached.get('strategy')):
            cached = _filter_cached_watchlist(cached)
            valid_picks = cached.get('picks') or []

            min_picks = 4 if user_country_subs else 1
            if len(valid_picks) >= min_picks:
                if "strategy" in cached:
                    cached["strategy"] = enrich_strategy_items(cached["strategy"], user_country_subs, currency)
                cached["country"] = country
                cached["currency"] = currency
                return cached

    # 1. Check Permissions & Daily Quota (Only when live generation is needed)
    try:
        validate_ai_access(db, current_user)
    except HTTPException as e:
        if e.status_code == 429:
            fallback = recommendations.get_cached_data(db, user_id=current_user.id, category=f"unified_insights_{country}")
            if fallback and (fallback.get('picks') or fallback.get('strategy')):
                fallback = _filter_cached_watchlist(fallback)
                if "strategy" in fallback:
                    fallback["strategy"] = enrich_strategy_items(fallback["strategy"], user_country_subs, currency)
                fallback['warning'] = "Daily AI refresh limit reached. Showing your cached insights until tomorrow's reset."
                fallback["country"] = country
                fallback["currency"] = currency
                return fallback

            # Convert dashboard recommendations into valid AIUnifiedResponse schema objects
            manual_recs = recommendations.get_dashboard_recommendations(db, user_id=current_user.id) or []
            fb_picks = []
            fb_strategy = []
            fb_gaps = []
            for rec in manual_recs:
                rtype = rec.get("type")
                if rtype == "trending" and rec.get("tmdb_id") and rec.get("poster_path"):
                    fb_picks.append({
                        "title": (rec.get("items") or [""])[0] or rec.get("service_name", ""),
                        "reason": rec.get("reason") or "Trending on your subscription this week.",
                        "service": rec.get("service_name", ""),
                        "tmdb_id": rec.get("tmdb_id"),
                        "media_type": rec.get("media_type") or "movie",
                        "poster_path": rec.get("poster_path"),
                        "vote_average": rec.get("vote_average"),
                        "overview": rec.get("overview"),
                    })
                elif rtype == "cancel" and rec.get("service_name"):
                    fb_strategy.append({
                        "action": "Cancel",
                        "service": rec.get("service_name"),
                        "reason": rec.get("reason") or "No active watchlist usage detected.",
                        "savings": rec.get("savings"),
                        "billing_cycle": rec.get("billing_cycle") or "monthly",
                    })
                elif rtype == "global_trending" and rec.get("tmdb_id") and rec.get("poster_path"):
                    fb_gaps.append({
                        "title": (rec.get("items") or [""])[0] or rec.get("service_name", ""),
                        "reason": rec.get("reason") or "Popular title outside your active subscriptions.",
                        "service": (rec.get("service_name") or "").replace("Available on ", ""),
                        "tmdb_id": rec.get("tmdb_id"),
                        "media_type": rec.get("media_type") or "movie",
                        "poster_path": rec.get("poster_path"),
                        "vote_average": rec.get("vote_average"),
                        "overview": rec.get("overview"),
                    })

            fb_strategy = enrich_strategy_items(fb_strategy, user_country_subs, currency)[:3]
            if fb_picks or fb_strategy:
                return {
                    "picks": fb_picks[:6],
                    "strategy": fb_strategy,
                    "gaps": fb_gaps[:3],
                    "country": country,
                    "currency": currency,
                    "warning": "Daily AI refresh limit reached. Showing trending titles until tomorrow's reset."
                }
        raise e

    # Gather Context
    watchlist = crud.get_watchlist(db, user_id=current_user.id, limit=10000)
    subs = db.query(models.Subscription).filter(
        models.Subscription.user_id == current_user.id,
        models.Subscription.is_active == True,
        models.Subscription.category == 'OTT',
        models.Subscription.country == country
    ).all()
    
    # Parse Preferences
    preferences = {}
    if current_user.preferences:
        try:
            preferences = json.loads(current_user.preferences)
        except:
            pass
            
    # Format Data
    history = [{"title": w.title, "status": w.status} for w in watchlist]
    ratings = [{"title": w.title, "rating": w.user_rating} for w in watchlist if w.user_rating]
    active_subs = [
        {
            "name": s.service_name,
            "cost": s.cost,
            "billing": s.billing_cycle,
             "currency": s.currency
        } for s in subs
    ]
    
    # 2. Extract Negative Context
    dropped_history = [
        {"title": w.title} for w in watchlist 
        if w.status == 'dropped' or (w.user_rating and w.user_rating <= 4)
    ]
    deal_breakers = preferences.get("deal_breakers", [])
    
    # 3. Extract Watchlist IDs for Hard Filtering & Skip Tracking
    watchlist_ids = {w.tmdb_id for w in watchlist}
    
    # 4. Handle "ignored/repetitive" recommendations Logic
    # We load old cache -> see if user ignored them -> increment count
    old_cache = recommendations.get_cached_data(db, user_id=current_user.id, category=f"unified_insights_{country}")
    
    ignored_counts = preferences.get("ai_skip_counts", {})
    dirty_pref = False
    
    # DEBUG SKIP removed to keep logs clean
    print(f"DEBUG: Processing {len(old_cache.get('picks', [])) if old_cache else 0} cached items for skips.")
    
    
    
    if old_cache and old_cache.get("picks"):
        for pick in old_cache["picks"]:
            pid = str(pick.get("tmdb_id")) # JSON keys are strings
            if not pid or pid == "None": continue
            
            # If item was shown but NOT added to watchlist (i.e. skipped)
            if int(pid) not in watchlist_ids:
                curr_count = ignored_counts.get(pid, 0)
                ignored_counts[pid] = curr_count + 1
                dirty_pref = True
            else:
                # If they added it, reset count (it's no longer ignored)
                if pid in ignored_counts:
                    del ignored_counts[pid]
                    dirty_pref = True
                    
    if dirty_pref:
        # Update in-memory for the AI prompt, but DO NOT save to DB yet.
        # We only save if AI generation succeeds to avoid inflation during errors.
        preferences["ai_skip_counts"] = ignored_counts 

        
    # Determine which titles are "Soft Banned" (Ignored > 2 times)
    ignored_titles = []
    if old_cache and old_cache.get("picks"): # Only ban if we have history
         for pick in old_cache["picks"]:
             pid = str(pick.get("tmdb_id"))
             if pid in ignored_counts and ignored_counts[pid] >= 2:
                  ignored_titles.append(pick.get("title"))

    # Compute deterministic watchlist coverage, regional DB plan options & swap metrics for Smart Strategy
    coverage_report = provider_utils.calculate_coverage_report(db, subs, watchlist, country, convert_to_usd)
    coverage_summary = _build_strategy_plan_context(db, subs, coverage_report, country, currency, preferences)
    
    watchlist_seeds = [
        {
            "tmdb_id": w.tmdb_id,
            "media_type": w.media_type,
            "title": w.title,
            "rating": w.user_rating,
            "vote_average": w.vote_average,
            "status": w.status,
            "genre_ids": w.genre_ids,
            "original_language": w.original_language,
        }
        for w in watchlist
        if (w.status or "").lower() != "dropped" and (not w.user_rating or w.user_rating >= 6)
    ]

    # Generate
    try:
        from google.api_core.exceptions import ResourceExhausted
        insights = ai_client.generate_unified_insights(
            user_history=history,
            user_ratings=ratings,
            active_subs=active_subs,
            preferences=preferences,
            dropped_history=dropped_history,
            deal_breakers=deal_breakers,
            ignored_titles=ignored_titles,
            ignored_ids={pid for pid, count in ignored_counts.items() if count >= 2},
            watchlist_ids=watchlist_ids,
            country=country,
            currency=currency,
            coverage_summary=coverage_summary,
            watchlist_seeds=watchlist_seeds,
        )

    except Exception as e:
         error_str = str(e)
         # Catch Quota limits AND General Failure (All models used)
         is_quota = "429" in error_str or "quota" in error_str.lower() or "ResourceExhausted" in error_str or "AI Generation Failed" in error_str
         
         if is_quota:
             print(f"DEBUG: AI Service Unavailable (Quota/Error): {e}")
             
             # 1. Try Cache
             fallback = recommendations.get_cached_data(db, user_id=current_user.id, category=f"unified_insights_{country}")
             if fallback and (fallback.get('picks') or fallback.get('strategy')):
                 if "strategy" in fallback:
                     fallback["strategy"] = enrich_strategy_items(fallback["strategy"], subs, currency)
                 fallback["country"] = country
                 fallback["currency"] = currency
                 fallback['warning'] = "AI is currently experiencing high demand. Viewing cached results from previous session."
                 return fallback
                 
             # 2. Return Unavailable State (Frontend will handle this)
             return {
                 "picks": [],
                 "strategy": [],
                 "gaps": [],
                 "warning": "AI_QUOTA_EXCEEDED"
             }
         
         # Reraise other errors
         print(f"ERROR: AI Generation Failed: {e}")
         raise e
    
    has_valid_insights = bool(
        insights and (insights.get("picks") or insights.get("strategy") or insights.get("gaps"))
    )
    if not has_valid_insights:
        fallback = recommendations.get_cached_data(db, user_id=current_user.id, category=f"unified_insights_{country}")
        if fallback and (fallback.get("picks") or fallback.get("strategy")):
            if "strategy" in fallback:
                fallback["strategy"] = enrich_strategy_items(fallback["strategy"], subs, currency)
            fallback["country"] = country
            fallback["currency"] = currency
            fallback["warning"] = "Could not refresh AI insights right now. Showing your cached results."
            return fallback
        return {"picks": [], "strategy": [], "gaps": []}

    # Enrich Strategy Items with their actual billing cycle from user subscriptions
    if "strategy" in insights:
        insights["strategy"] = enrich_strategy_items(insights["strategy"], subs, currency)
        
    # Cache
    insights["country"] = country
    insights["currency"] = currency
    recommendations.set_cached_data(db, user_id=current_user.id, category=f"unified_insights_{country}", data=insights)
    
    # SUCCESS: Now we save the skip counts (if any)
    if dirty_pref:
        current_user.preferences = json.dumps(preferences)
        db.merge(current_user)
        db.commit()
    
    # Update Usage (Admin Control)
    crud.update_user_ai_usage(db, current_user.id)
    
    return insights

@app.get("/subscriptions/coverage")
def get_subscription_coverage(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(dependencies.get_current_user)
):
    """
    Returns an accurate coverage breakdown of how well the user's active OTT
    subscriptions cover their watchlist, using multi-provider TMDB flatrate data,
    excluding dropped titles from utility and excluding watched items from suggestions.
    """
    country = current_user.country or "US"

    subs = db.query(models.Subscription).filter(
        models.Subscription.user_id == current_user.id,
        models.Subscription.is_active == True,
        models.Subscription.category == "OTT",
        models.Subscription.country == country
    ).all()

    watchlist = db.query(models.WatchlistItem).filter(
        models.WatchlistItem.user_id == current_user.id
    ).all()

    for sub in subs:
        service = db.query(models.Service).filter(
            models.Service.name == sub.service_name,
            (models.Service.country == sub.country) | (models.Service.country == "US")
        ).order_by(desc(models.Service.country == sub.country)).first()
        if service:
            sub.logo_url = service.logo_url

    report = provider_utils.calculate_coverage_report(db, subs, watchlist, country, convert_to_usd)
    report.pop("_active_queue_counts", None)
    return report


@app.get("/services/", response_model=list[schemas.Service])
def read_services(country: str = None, db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    target_country = country if country else (current_user.country or "US")
    return crud.get_services(db, country=target_country)

@app.get("/services/{service_id}/plans", response_model=list[schemas.Plan])
def read_plans(service_id: int, country: str = None, db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    target_country = country if country else (current_user.country or "US")
    return crud.get_plans(db, service_id=service_id, country=target_country)

@app.put("/users/me", response_model=schemas.User)
def update_user_me(country: str, db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    return crud.update_user_profile(db, user_id=current_user.id, country=country)

@app.put("/users/me/preferences", response_model=schemas.User)
def update_user_preferences(preferences: schemas.UserPreferences, background_tasks: BackgroundTasks, db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    updated = crud.update_user_preferences(db, user_id=current_user.id, preferences=preferences)
    invalidate_insights_cache(db, current_user.id, include_similar=True)
    background_tasks.add_task(bg_refresh_recs, current_user.id)
    return updated

@app.get("/media/{media_type}/{tmdb_id}/providers")
def get_media_providers(media_type: str, tmdb_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    """Fetch watch providers for a specific media item based on user's country"""
    import tmdb_client
    return tmdb_client.get_watch_providers(media_type, tmdb_id, region=current_user.country)

@app.get("/media/{media_type}/{tmdb_id}/details")
def get_media_details(media_type: str, tmdb_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(dependencies.get_current_user)):
    """Fetch full details for a specific media item"""
    import tmdb_client
    return tmdb_client.get_details(media_type, tmdb_id)

@app.post("/feedback/report")
def report_issue(
    payload: dict,
    current_user: models.User = Depends(dependencies.get_current_user)
):
    """Create a GitHub Issue from user feedback, with optional screenshot"""
    import requests as req
    import uuid
    
    category = payload.get("category", "other")
    description = payload.get("description", "").strip()
    screenshots = payload.get("screenshots", [])  # [{base64, name}, ...]
    
    if not description:
        raise HTTPException(status_code=400, detail="Description is required")
    
    # Map category to GitHub label
    label_map = {
        "bug": "bug",
        "feature": "enhancement",
        "other": "feedback"
    }
    label = label_map.get(category, "feedback")
    
    github_pat = settings.GITHUB_PAT
    github_repo = settings.GITHUB_REPO
    gh_headers = {
        "Authorization": f"token {github_pat}",
        "Accept": "application/vnd.github.v3+json"
    }
    
    if not github_pat:
        raise HTTPException(status_code=500, detail="GitHub integration not configured")
    
    # Upload screenshots if provided
    screenshot_md = ""
    if screenshots:
        uploaded_images = []
        for sc in screenshots[:3]:  # Max 3
            try:
                sc_name = sc.get("name", "screenshot.png")
                sc_b64 = sc.get("base64", "")
                if not sc_b64:
                    continue
                    
                unique_name = f"{uuid.uuid4().hex[:8]}_{sc_name}"
                file_path = f".feedback/{unique_name}"
                
                upload_resp = req.put(
                    f"https://api.github.com/repos/{github_repo}/contents/{file_path}",
                    headers=gh_headers,
                    json={
                        "message": f"Upload feedback screenshot: {unique_name}",
                        "content": sc_b64
                    },
                    timeout=15
                )
                
                if upload_resp.status_code in [200, 201]:
                    download_url = upload_resp.json().get("content", {}).get("download_url", "")
                    if download_url:
                        uploaded_images.append(download_url)
                        logger.info(f"Screenshot uploaded: {file_path}")
                else:
                    logger.warning(f"Screenshot upload failed: {upload_resp.status_code}")
            except Exception as e:
                logger.warning(f"Screenshot upload failed: {e}")
        
        if uploaded_images:
            screenshot_md = "\n\n### Screenshots\n"
            for url in uploaded_images:
                screenshot_md += f"![Screenshot]({url})\n"
    
    # Build issue title and body
    title = f"[{category.upper()}] User Report from {current_user.email}"
    body = f"""### Category
**{category.capitalize()}**

### Description
{description}
{screenshot_md}
---
**Reported by:** {current_user.email}
**Country:** {current_user.country or 'Not set'}
**Submitted at:** {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}
"""
    
    try:
        response = req.post(
            f"https://api.github.com/repos/{github_repo}/issues",
            headers=gh_headers,
            json={
                "title": title,
                "body": body,
                "labels": [label]
            },
            timeout=10
        )
        
        if response.status_code == 201:
            issue_data = response.json()
            logger.info(f"GitHub Issue #{issue_data['number']} created by {current_user.email}")
            return {"message": "Issue reported successfully", "issue_number": issue_data["number"]}
        else:
            logger.error(f"GitHub API error: {response.status_code} {response.text}")
            raise HTTPException(status_code=500, detail="Failed to create issue")
    except Exception as e:
        logger.error(f"Failed to report issue: {e}")
        raise HTTPException(status_code=500, detail="Failed to report issue")

@app.get("/")
def read_root():
    return {"Hello": "World"}
