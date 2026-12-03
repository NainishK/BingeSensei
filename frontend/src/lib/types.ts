export interface Subscription {
    id: number;
    service_name: string;
    cost: number;
    currency: string;
    billing_cycle: string;
    start_date: string;
    next_billing_date: string;
    is_active: boolean;
    logo_url?: string;
    category: string;
}

export interface WatchlistItem {
    id: number;
    tmdb_id: number;
    title: string;
    media_type: string;
    poster_path?: string;
    status: string;
    vote_average?: number;
    overview?: string;
    user_rating?: number; // 1-10 (mapped to stars)
}

export interface Recommendation {
    type: 'watch_now' | 'cancel' | 'subscribe' | 'similar_content' | 'similar' | 'discovery' | 'discovery_explore' | 'trending' | 'global_trending';
    service_name: string;
    is_on_sub?: boolean;
    logo_url?: string;
    items: string[];
    reason: string;
    cost: number;
    savings: number;
    score: number;
    tmdb_id?: number;
    media_type?: string;
    poster_path?: string;
    backdrop_path?: string;
    release_date?: string;
    vote_average?: number;
    overview?: string;
    genre_ids?: number[];
    original_language?: string;
    billing_cycle?: string;
    billing_status?: 'active' | 'due_soon' | 'renewal_due';
    days_until_renewal?: number | null;
}

export interface Service {
    id: number;
    name: string;
    logo_url?: string;
    category: string;
    country?: string;
}

export interface Plan {
    id: number;
    name: string;
    cost: number;
    currency: string;
    billing_cycle: string;
    country?: string;
}

export interface AIRecommendation {
    title: string;
    reason: string;
    service: string;
    tmdb_id?: number;
    media_type?: string;
    poster_path?: string;
    backdrop_path?: string;
    release_date?: string;
    vote_average?: number;
    overview?: string;
    logo_url?: string;
    providers?: string[];  // TMDB regional provider names (lowercase)
}

export interface UserPreferences {
    target_budget?: number;
    target_currency?: string;
    watch_time_weekly?: number;
    household_size?: string;
    languages?: string[];
    viewing_style?: string;
    devices?: string[];
    deal_breakers?: string[];
}

export interface AIStrategyItem {
    action: string;
    service: string;
    reason: string;
    savings?: number;
    billing_cycle?: string;
    replace_with?: string;
    estimated_cost?: number;
    currency?: string;
}

export interface AIGapItem {
    title: string;
    service: string;
    reason: string;
    tmdb_id?: number;
    media_type?: string;
    poster_path?: string;
    overview?: string;
    vote_average?: number;
    providers?: string[];  // TMDB regional provider names (lowercase)
}

export interface AIUnifiedResponse {
    picks: AIRecommendation[];
    strategy: AIStrategyItem[];
    gaps: AIGapItem[];
    warning?: string;
    country?: string;
    currency?: string;
}
