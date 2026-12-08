# Changelog

All notable changes to **BingeSensei** (formerly Smart Subscription Manager).

## [2.0.0] - 2026-12-08

### 🚀 Major Features
-   **Landing Page Showcase & Lightbox**:
    -   Added interactive `FeatureShowcaseSlider`, full-bleed trending hero carousel, and rotating hero copy.
    -   Added compressed WebP screenshot previews that load full-resolution images on expand, with desktop zoom controls and mobile pinch-to-zoom.
-   **Direct Streaming Links**:
    -   Made "Where to Watch" provider badges and Overview **Quick Watch** buttons link directly to streaming-service search pages.
-   **AI Quota & Catalog Sync**:
    -   Added 2/day AI insight quota, swap/plan strategy recommendations, and catalog price synchronization.

### ✨ UX Improvements
-   **Unified Inline Search**: Added animated inline search bar, preserved search query when closing without clearing, and fixed mobile search layout.
-   **Overview & Explore**: Added Coverage value tiers, Consider Adding filters, sliding filter pills, and Day/Night theme switch.
-   **Multi-Region Radar & Calendar**: Fixed multi-region Release Radar/Calendar filtering and trending cache invalidation.

## [1.9.0] - 2026-11-24

### 🚀 Major Features
-   **Release Radar & Story Reel**: Follow priority TV shows, view fresh and upcoming drops in a story reel, and automatically resurrect "Watched" shows when new seasons drop.
-   **Release Calendar & Subscription Heatmap**: Full-month interactive calendar grid, Weekly Runway view, 4-week rolling episode radar with parallel fetching, and monthly Subscription Heatmap with financial value scorecards.
-   **Watchlist Dynamic Island & External Badges**: Added Apple-style sticky status bar on Watchlist and external database links (IMDb, TMDB, AniList, MyAnimeList) in Media Details.

### ✨ UX Improvements & SEO
-   **Calendar Performance**: Added instant cache and skeleton loaders for episode schedules.
-   **SEO & Analytics**: Integrated Google Tag Manager and JSON-LD structured data graph.

## [1.8.0] - 2026-08-18

### 🚀 Major Features
-   **Multi-Format Watchlist Import/Export**: Added full import/export engine supporting BingeSensei CSV/JSON, IMDb CSV, Letterboxd CSV, MyAnimeList XML, and AniList JSON with parallel TMDB resolution.
-   **Recommendation & Watchlist Polish**: Added infinite scroll, OTT watchlist filters, mobile filter dropdowns, and a separate 24h Trending cache.
-   **Dynamic AI Strategy**: Enriched AI strategy with dynamic billing cycles and regional watch-provider filtering.

## [1.7.0] - 2026-07-29

### 🚀 Major Features
-   **Coverage Dashboard & Quick Watch**: Added watchlist coverage percentages, projected value scores, "Consider Adding" service suggestions, and compact Quick Watch rows with episode steppers.
-   **Global 16-Country Support**: Expanded regional support to 16 countries with native currency pricing, cross-browser flags, regional data isolation, and dynamic region-aware AI insights.
-   **BingeSensei Rebrand & Landing Redesign**: Rebranded from SmartSubs to BingeSensei with a redesigned landing page, Day/Night/System theme toggle, and OpenGraph/SEO metadata.
-   **Auth & Renewal Alerts**: Added Forgot/Reset Password flow (Resend SDK) and opt-in subscription renewal email notifications via daily cron.
-   **Performance**: Implemented Stale-While-Revalidate (SWR) caching and dark-mode shimmer skeletons across dashboard pages.

## [1.6.0] - 2026-04-20

### 🚀 Major Features
-   **PWA Support**: Added service worker, web manifest, and smart redirect for logged-in users.
-   **In-App Bug Reporting**: Added GitHub Issues bug reporting with category selector and up to 3 screenshot attachments.
-   **Watchlist & Catalog Enhancements**:
    -   Added **Anime** badge and mutually exclusive filter for Japanese animation titles.
    -   Added colored status themes, personal notes in Media Details, inline quick-rating popover, and search type filters.
    -   Added searchable service selector and custom subscription support.

## [1.5.0] - 2026-02-14

### 🚀 Major Features
-   **Smart Profile Persistence**:
    -   **Regional Profiles**: User preferences (Budget, Household Size, Platform Selection) are now saved independently per region (US/IN).
    -   **Clean Slate**: Switching to a new region provides a fresh start without inheriting unrelated settings from previous regions.
-   **Enhanced Onboarding**:
    -   **Google Sign-Up**: New users can now restartlessly sign up using their Google Account directly from the registration page.
    -   **Streamlined Regions**: Region selection is now focused on supported territories (🇺🇸 US and 🇮🇳 IN).

### ✨ UX Improvements
-   **AI Insights**:
    -   **Context-Aware Generation**: Validates data presence before generating insights to prevent empty results.
    -   **Smart Strategy**: Added "Generate Insights" capability directly to the Strategy tab.
    -   **Region Safety**: Prevents accidental auto-generation when switching regions until data is available.
-   **Dark Mode Polish**: Fixed visibility issues for selected profile options (Language/Device pills) in dark themes.

### 🐛 Bug Fixes
-   **Budget Accuracy**: Resolved a mutation bug where budgets would drift (e.g., 500 -> 498) due to currency conversion rounding.
-   **Dashboards**: Fixed data leakage where "Quick Watch" and "Stats" would show cached data from the wrong region.

## [1.4.0] - 2026-02-10

### 🚀 Major Features
-   **Profile Dashboard**: Renamed "Settings" to "Profile", creating a dedicated home for identity management.
-   **Google Account Linking**:
    -   **Connect**: Existing email users can now link their Google Account for one-click login.
    -   **Disconnect**: Added safe unlink functionality with password verification to prevent lockouts.
-   **Production OAuth**: Implemented robust environment-based configuration (`FRONTEND_URL`) to support separate Dev/Prod OAuth flows.

### ✨ UX Improvements
-   **Custom Confirmations**: Replaced native browser alerts with a cohesive `ConfirmationModal` for dangerous actions (Logout, Disconnect).
-   **General Settings**: Consolidated regional preferences into a scalable "General Settings" section.

### 🧹 Maintenance
-   **Code Cleanup**: Organized backend structure by moving debug scripts to `backend/scripts/`.
-   **Security**: Enforced password checks before allowing OAuth unlinking.

## [1.3.0] - 2026-01-22

### 🧠 AI Intelligence Center
-   **Metadata Integrity**: Fixed a schema issue where ratings and synopsis were stripped from "Missing Out" items. Now displays rich metadata for all recommendations.
-   **Strict Deduplication**: AI now cross-references your Watchlist to completely eliminate "Missing Out" suggestions you've already added or watched (e.g. "Severance").
-   **Aggressive Text Cleaning**: Improved regex engines to strip phantom "0" and "0.0" artifacts from AI text generation in Smart Strategy cards.
-   **UX Polish**:
    -   **Unified Loading**: "Analyzing..." overlay now visible across all tabs.
    -   **Smart Refresh**: Button now shows "Refreshing..." state, spins, and prevents double-clicks.

### 🐛 Bug Fixes
-   **Mobile UI**: Resolved layout overflow issues in the navigation bar and fixed loading glitches on the Watchlist screen.
-   **Deployment**: Fixed a build-breaking TypeScript error in `MediaDetailsModal.tsx` by updating the `MediaDetails` interface.
-   **Validation**: Enhanced `ai_client.py` validation to perform "deep fetches" if initial TMDB search results lack critical data.

### 🧹 Maintenance
-   **Quota Reset**: Cleared stale cache and reset user AI quotas to ensure fresh data generation after fixes.

## [1.2.0] - 2026-01-10

### 🚀 New Features
-   **Mobile "Pop Out" Details**: The Media Details modal now features a stunning glassmorphism header with a floating poster effect on mobile devices.
-   **Optimized Mobile Ratings**: Redesigned the "Your Rating" and "My Progress" sections to use a compact, side-by-side grid layout, saving screen space.
-   **FanCode Integration**: Added "FanCode" to the service catalog (categorized as Sports/Other) with support for standard plans.
-   **Unified Back-to-Top**: Standardized the "Back to Top" button style (White/Slate) across the Dashboard, Subscriptions, and Recommendations pages.

### 🐛 Bug Fixes
-   **Watchlist Visibility**: Fixed a bug where the "Back to Top" button was hidden on the Desktop Watchlist page.
-   **Build Hotfixes**: Resolved TypeScript implicit `any` errors in the Watchlist page (`map` and `filter` functions) that were blocking deployment.
-   **Data Integerity**: Corrected FanCode's category from OTT to OTHER to prevent it from cluttering the TV/Movie tracking stats.

### 🧹 Maintenance
-   **Code Cleanup**: Removed temporary debug scripts and artifacts.
-   **Deployment**: Ran metadata backfills to ensure data consistency across environments.

## [1.1.0] - 2025-12-28

### 🚀 Major Features
-   **Media Lifecycle**: Added **"Paused"** and **"Dropped"** statuses to better track your viewing habits (beyond just Watching/Plan to Watch).
-   **Power Filters**:
    -   **By Type**: Filter specifically for *Movies* or *TV Shows*.
    -   **By Service**: "Not on My Services" filter to quickly find content you need to rent/buy or subscribe for.
    -   **By Provider**: Filter by specific streaming platforms (e.g., Netflix, Prime).
-   **Progress Tracking**: Integrated Season/Episode counters for TV shows.
-   **Layout Options**: Toggle between **Grid View** (Visual) and **List View** (Compact).

### ✨ Improvements
-   **Real-Time Search**: Instant filtering by title.
-   **Media Details Modal**: Comprehensive details view for Synopsis, Cast, and Provider info.
-   **Rating System**: 10-star rating capability with visual star/half-star feedback.
