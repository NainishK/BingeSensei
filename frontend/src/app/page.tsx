'use client';

import { useState, useEffect, useRef } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { Search, Wallet, Sparkles, ChevronRight, BookmarkCheck, Calendar, Compass } from 'lucide-react';
import FeatureShowcaseSlider, { ShowcaseSlide } from '@/components/landing/FeatureShowcaseSlider';
import AuthRedirect from '@/components/AuthRedirect';
import RegionPill from '@/components/landing/RegionPill';
import LandingTrendingShowcase from '@/components/landing/LandingTrendingShowcase';
import { PublicMediaItem } from '@/lib/publicTypes';
import styles from './page.module.css';

const API_BASE = (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000').replace(/\/$/, '');

const SUPPORTED_COUNTRIES = ['US', 'IN', 'GB', 'CA', 'AU', 'DE', 'FR', 'ES', 'IT', 'NL', 'JP', 'SG', 'PH', 'NZ', 'BR', 'MX'];

const GENRES = [
    { label: 'All', value: '' },
    { label: 'Action', value: 'action' },
    { label: 'Drama', value: 'drama' },
    { label: 'Anime', value: 'anime' },
    { label: 'Sci-Fi', value: 'scifi' },
    { label: 'Comedy', value: 'comedy' },
    { label: 'Thriller', value: 'thriller' },
];

const HERO_ROTATING_WORDS = [
    'subscriptions.',
    'watchlist.',
    'discoveries.',
    'calendar.',
    'progress.',
];

export default function Home() {
    const [region, setRegion] = useState('US');
    const [regionReady, setRegionReady] = useState(false);
    const [genre, setGenre] = useState('');
    const [trendingItems, setTrendingItems] = useState<PublicMediaItem[]>([]);
    const [trendingLoading, setTrendingLoading] = useState(true);
    const [wordState, setWordState] = useState<{ index: number; prev: number | null }>({
        index: 0,
        prev: null,
    });
    const [wordWidth, setWordWidth] = useState<number | undefined>(undefined);
    const activeWordRef = useRef<HTMLSpanElement | null>(null);

    // Cycle rotating hero focus word cleanly every 2.6s
    useEffect(() => {
        const timer = setInterval(() => {
            setWordState((s) => ({
                index: (s.index + 1) % HERO_ROTATING_WORDS.length,
                prev: s.index,
            }));
        }, 2600);
        return () => clearInterval(timer);
    }, []);

    // Keep rotating word container width smoothly matched to active word
    useEffect(() => {
        const updateWidth = () => {
            if (activeWordRef.current) {
                setWordWidth(activeWordRef.current.offsetWidth);
            }
        };
        const rafId = requestAnimationFrame(updateWidth);
        window.addEventListener('resize', updateWidth);
        return () => {
            cancelAnimationFrame(rafId);
            window.removeEventListener('resize', updateWidth);
        };
    }, [wordState.index]);

    const overviewSlides: ShowcaseSlide[] = [
        {
            src: '/screenshots/overview.png',
            alt: 'BingeSensei Dashboard Overview',
            label: 'Dashboard Overview',
            caption: 'Monthly spend, active streaming plans, utilization scores, and upcoming highlights in one command center.',
        },
    ];

    const watchlistSlides: ShowcaseSlide[] = [
        {
            src: '/screenshots/watchlist.png',
            alt: 'Unified Watchlist Grid',
            label: 'Watchlist Grid',
            caption: 'Organize movies, series, and anime across all platforms with clear status tabs and filters.',
        },
        {
            src: '/screenshots/watchlist_item_details1.png',
            alt: 'Watchlist Card Popout Details',
            label: 'Popout & Progress',
            caption: 'Toggle Release Radar, rate titles, log season/episode progress, and open IMDb, TMDB, AniList, or MAL.',
        },
        {
            src: '/screenshots/watchlist_item_details2.png',
            alt: 'Streaming Availability and Similar Titles',
            label: 'Where to Watch',
            caption: 'See where a show streams in your region and jump directly into similar recommendations.',
        },
    ];

    const exploreSlides: ShowcaseSlide[] = [
        {
            src: '/screenshots/recommendations1.png',
            alt: 'Explore Top Recommendations',
            label: 'Curated For You',
            caption: 'Surface picks tailored to your ratings and active subscriptions without digging through five apps.',
        },
        {
            src: '/screenshots/recommendations2.png',
            alt: 'More Regional Recommendations',
            label: 'Regional Discovery',
            caption: 'Filter movies, TV, and anime by availability across the streaming services you pay for.',
        },
        {
            src: '/screenshots/search.png',
            alt: 'Instant Regional Search',
            label: 'Instant Search',
            caption: 'Check where any title streams in seconds before spending extra on a rental.',
        },
    ];

    const subscriptionSlides: ShowcaseSlide[] = [
        {
            src: '/screenshots/subscriptions.png',
            alt: 'Manage Active Subscriptions',
            label: 'Active Services',
            caption: 'Keep every monthly and annual plan organized with billing details and regional pricing.',
        },
        {
            src: '/screenshots/spending.png',
            alt: 'Monthly Spending Analytics',
            label: 'Spend Insights',
            caption: 'See total monthly commitments and how much entertainment value each plan delivers.',
        },
        {
            src: '/screenshots/unused_alert.png',
            alt: 'Unused Subscription Alert',
            label: 'Waste Alerts',
            caption: 'Catch forgotten or low-utilization subscriptions early so you can pause or cancel in time.',
        },
    ];

    // Auto-detect region on mount
    useEffect(() => {
        const stored = localStorage.getItem('guest_region');
        if (stored) {
            setRegion(stored);
            setRegionReady(true);
            return;
        }
        fetch('https://ipinfo.io/json')
            .then(r => r.json())
            .then(data => {
                const country = (data.country || 'US').toUpperCase();
                const supported = SUPPORTED_COUNTRIES.includes(country) ? country : 'US';
                setRegion(supported);
                localStorage.setItem('guest_region', supported);
            })
            .catch(() => setRegion('US'))
            .finally(() => setRegionReady(true));
    }, []);

    // Fetch trending when region or genre changes (keep existing slides visible while fetching next category)
    useEffect(() => {
        if (!regionReady) return;
        setTrendingLoading(true);
        const params = new URLSearchParams({ region });
        if (genre) params.set('genre', genre);
        fetch(`${API_BASE}/public/trending?${params}`)
            .then(r => {
                if (!r.ok) {
                    throw new Error(`HTTP error! status: ${r.status}`);
                }
                return r.json();
            })
            .then(data => setTrendingItems(Array.isArray(data) ? data : []))
            .catch(err => {
                console.error("Home error fetching trending items from:", `${API_BASE}/public/trending`, err);
                setTrendingItems([]);
            })
            .finally(() => setTrendingLoading(false));
    }, [region, genre, regionReady]);

    const handleRegionChange = (newRegion: string) => {
        setRegion(newRegion);
        localStorage.setItem('guest_region', newRegion);
    };

    return (
        <main className={styles.main}>
            <AuthRedirect />

            {/* ── Navigation ── */}
            <nav className={styles.nav}>
                <div className={styles.brandContainer}>
                    <Image
                        src="/logo-dark-theme-final-v3.png"
                        alt="BingeSensei Logo"
                        width={160}
                        height={43}
                        className={styles.brandLogo}
                        style={{ objectFit: 'contain' }}
                        priority
                    />
                </div>
                <div className={styles.navLinks}>
                    <RegionPill region={region} onChange={handleRegionChange} />
                    <Link href="/login" className={styles.navLink}>Log In</Link>
                    <Link href="/signup" className={styles.loginBtn}>Get Started</Link>
                </div>
            </nav>

            {/* ── Full-Bleed Explore Trending Hero Spotlight (Top of Landing, no login needed) ── */}
            <LandingTrendingShowcase
                items={trendingItems}
                loading={trendingLoading}
                region={region}
                genre={genre}
                genres={GENRES}
                onGenreChange={setGenre}
            />

            {/* ── Value Proposition Hero ── */}
            <section className={styles.hero}>
                <div className={styles.heroContent}>
                    <h1 className={styles.title}>
                        <span className={styles.titleLine}>
                            <span className={styles.titleStatic}>Your&nbsp;</span>
                            <span
                                className={styles.titleRotateSlot}
                                style={{ width: wordWidth ? `${wordWidth}px` : undefined }}
                            >
                                {wordState.prev !== null && (
                                    <span
                                        key={`out-${wordState.prev}-${wordState.index}`}
                                        aria-hidden="true"
                                        className={`${styles.titleRotateWord} ${styles.titleRotateWordOut}`}
                                    >
                                        {HERO_ROTATING_WORDS[wordState.prev]}
                                    </span>
                                )}
                                <span
                                    key={`in-${wordState.index}`}
                                    ref={activeWordRef}
                                    className={`${styles.titleRotateWord} ${
                                        wordState.prev !== null ? styles.titleRotateWordIn : ''
                                    }`}
                                >
                                    {HERO_ROTATING_WORDS[wordState.index]}
                                </span>
                            </span>
                        </span>
                        <span className={styles.titleHighlight}>One unified dashboard.</span>
                    </h1>
                    <p className={styles.subtitle}>
                        Track your watchlist across every streaming service, explore what&apos;s trending
                        in your region, follow upcoming release dates, and cut forgotten subscriptions
                        before they renew.
                    </p>
                    {/* Feature highlights */}
                    <div className={styles.featurePills}>
                        <span className={styles.featurePill}><BookmarkCheck size={14} /> Unified Watchlist</span>
                        <span className={styles.featurePill}><Search size={14} /> Explore &amp; Search</span>
                        <span className={styles.featurePill}><Calendar size={14} /> Release Calendar</span>
                        <span className={styles.featurePill}><Sparkles size={14} /> Smart Picks</span>
                        <span className={styles.featurePill}><Wallet size={14} /> Kill Waste</span>
                    </div>
                    <div className={styles.ctaGroup}>
                        <Link href="/signup" className={styles.primaryBtn}>
                            Get Started Free →
                        </Link>
                        <a href="#features" className={styles.secondaryBtn}>
                            See How It Works ↓
                        </a>
                    </div>
                </div>
            </section>

            {/* ── Dashboard Overview Lead Showcase ── */}
            <section className={styles.visualSection}>
                <div className={styles.overviewContainer}>
                    <div className={styles.overviewHeader}>
                        <span className={styles.overviewEyebrow}>Inside Your Command Center</span>
                        <h2 className={styles.overviewHeading}>Everything you watch &amp; pay, side by side.</h2>
                    </div>
                    <FeatureShowcaseSlider slides={overviewSlides} variant="wide" priorityFirst />
                </div>
            </section>

            {/* ── Feature Highlights ── */}
            <section id="features" className={styles.features}>
                <div className={styles.featureRow}>
                    <div className={styles.featureContent}>
                        <div className={styles.featureIcon}><BookmarkCheck size={30} color="#60a5fa" /></div>
                        <h3 className={styles.featureTitle}>One Watchlist, Deep Per-Title Control.</h3>
                        <p className={styles.featureDesc}>
                            Save movies, series, and anime into a unified library. Open any card to toggle
                            Release Radar alerts, rate titles, log episode progress, check regional streaming,
                            and jump straight to IMDb, TMDB, AniList, or MyAnimeList.
                        </p>
                    </div>
                    <div className={styles.featureVisual}>
                        <FeatureShowcaseSlider slides={watchlistSlides} />
                    </div>
                </div>

                <div className={`${styles.featureRow} ${styles.reversed}`}>
                    <div className={styles.featureContent}>
                        <div className={styles.featureIcon}><Compass size={30} color="#c084fc" /></div>
                        <h3 className={styles.featureTitle}>Explore &amp; Find Where It Streams.</h3>
                        <p className={styles.featureDesc}>
                            Discover picks matched to your taste and active services, browse regional trending
                            hits, or search any show or movie instantly so you never pay extra for a title your
                            subscriptions already include.
                        </p>
                    </div>
                    <div className={styles.featureVisual}>
                        <FeatureShowcaseSlider slides={exploreSlides} />
                    </div>
                </div>

                <div className={styles.featureRow}>
                    <div className={styles.featureContent}>
                        <div className={styles.featureIcon}><Wallet size={30} color="#34d399" /></div>
                        <h3 className={styles.featureTitle}>Cut Waste. Keep What You Watch.</h3>
                        <p className={styles.featureDesc}>
                            Monitor monthly spend, catch idle subscriptions early, and track upcoming drops on
                            your personal release calendar so every active plan delivers real value.
                        </p>
                    </div>
                    <div className={styles.featureVisual}>
                        <FeatureShowcaseSlider slides={subscriptionSlides} />
                    </div>
                </div>
            </section>

            {/* ── Join CTA Banner ── */}
            <section className={styles.joinBanner}>
                <div className={styles.joinInner}>
                    <div className={styles.joinText}>
                        <h2 className={styles.joinTitle}>Your entire streaming life, organized.</h2>
                        <p className={styles.joinSubtitle}>
                            Build one watchlist, follow episode &amp; movie drops on your calendar, discover what to watch next, and cut what you don&apos;t watch.
                        </p>
                    </div>
                    <Link href="/signup" className={styles.joinBtn}>
                        Start for Free <ChevronRight size={18} />
                    </Link>
                </div>
            </section>

            {/* ── Footer ── */}
            <footer className={styles.footer}>
                <div className={styles.footerContainer}>
                    <div>
                        <div className={styles.footerBrand}>Binge<span>Sensei</span></div>
                        <p className={styles.footerCopyright}>
                            © {new Date().getFullYear()} BingeSensei. All rights reserved.
                        </p>
                    </div>
                    <div className={styles.footerLinks}>
                        <Link href="/privacy" className={styles.footerLink}>Privacy Policy</Link>
                        <Link href="/terms" className={styles.footerLink}>Terms of Service</Link>
                    </div>
                </div>
            </footer>
        </main>
    );
}
