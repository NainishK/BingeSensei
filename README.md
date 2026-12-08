# 💎 BingeSensei

**Smart Optimization for Your Streaming Life.**

![Dashboard Overview](frontend/public/screenshots/overview-1.png)

Stop wasting money on unused subscriptions. **BingeSensei** helps you track your streaming spend, maximize what you watch across active services, follow upcoming episode drops, and optimize your subscription rotation.

## ✨ Key Features

- 📊 **Command Center & Coverage Dashboard**
  ![Coverage and Quick Watch](frontend/public/screenshots/overview-2.png)
  - **Spending & Value Scores**: Track monthly/yearly streaming spend, spot underutilized "zombie" subscriptions, and see what percentage of your watchlist your active plans cover.
  - **Quick Watch & Consider Adding**: Jump straight into titles with direct streaming-service links, and see which unsubscribed services unlock the most value from your watchlist.

- 🧭 **Explore & Smart Strategy**
  ![Explore and Trending](frontend/public/screenshots/explore-1.png)
  - **Trending & Personalized Picks**: Browse weekly trending hits, non-AI "You Might Like" recommendations matched to your library, and optional AI-assisted curated picks.
  - **Subscription Strategy**: Get clear keep, cancel, swap, or rotate guidance based on your viewing habits and budget.

- 💳 **Subscription & Renewal Tracking**
  ![Subscriptions Breakdown](frontend/public/screenshots/subscriptions.png)
  - **Multi-Region & Custom Plans**: Supports 16 countries with native currencies, custom subscriptions, billing cycles, and opt-in email renewal alerts.

- 📺 **Unified Watchlist & Multi-Format Import/Export**
  ![Watchlist Grid](frontend/public/screenshots/watchlist-1.png)
  - **One Library, All Services**: Track movies, TV shows, and anime with episode progress, personal notes, ratings, and direct "Where to Watch" links.
  - **Easy Migration**: Import from IMDb, Letterboxd, MyAnimeList, AniList, or CSV/JSON and export your library anytime.

- 📅 **Release Radar & Subscription Heatmap**
  ![Release Calendar and Heatmap](frontend/public/screenshots/calender.png)
  - **Never Miss a Drop**: Follow priority shows on a Weekly Runway and Monthly Release Calendar, plus a Subscription Heatmap showing monthly value per service.

- 🌍 **Modern UX, Auth & PWA**
  - Google OAuth & email/password authentication, Day/Night/System themes, unified search, and installable PWA support.

## 🛠️ Tech Stack

### Frontend
- **Framework**: Next.js 16 (App Router)
- **Language**: TypeScript
- **Styling**: Vanilla CSS Modules (Custom Glassmorphism Design System)
- **Icons**: Lucide React

### Backend
- **Framework**: FastAPI
- **ORM**: SQLAlchemy
- **Database**: SQLite (Dev) / Postgres (Prod ready)
- **Validation**: Pydantic

## 🚀 Getting Started

### Prerequisites
- Node.js 18+
- Python 3.10+

### 1. Backend Setup

```bash
cd backend
python -m venv venv
# Windows
venv\Scripts\activate
# Mac/Linux
source venv/bin/activate

pip install -r requirements.txt
```

**Environment Variables (`backend/.env`)**:
Create a `.env` file in the `backend` directory:
```env
DATABASE_URL=sqlite:///./sql_app.db
SECRET_KEY=your_super_secret_key_here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
TMDB_API_KEY=your_tmdb_api_key
GEMINI_API_KEY=your_google_gemini_api_key
```

**Run Server**:
```bash
uvicorn main:app --reload --port 8000
```

### 2. Frontend Setup

```bash
cd frontend
npm install
```

**Environment Variables (`frontend/.env.local`)**:
Create a `.env.local` file in the `frontend` directory:
```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

**Run App**:
```bash
npm run dev
```

Visit `http://localhost:3000` to start optimizing!
