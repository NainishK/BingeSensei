'use client';

import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { X, Star, Calendar, Clock, Film, Tv, Plus, Minus, Zap } from 'lucide-react';
import api from '@/lib/api';
import StarRating from './StarRating';
import { ImdbLogo, MalLogo, AnilistLogo, TmdbLogo } from './DatabaseLogos';
import styles from './MediaDetailsModal.module.css';

interface MediaDetailsModalProps {
    visible: boolean;
    onClose: () => void;
    mediaType: string;
    tmdbId: number;
    initialData?: {
        title: string;
        poster_path?: string;
        overview: string;
        vote_average?: number;
    };
    addedAt?: string;
    userRating?: number;
    onRate?: (rating: number) => void;
    // Progress Tracking
    dbId?: number;
    currentSeason?: number;
    currentEpisode?: number;
    onProgressChange?: (season: number, episode: number) => void;
    notes?: string;
    onNotesChange?: (notes: string) => void;
    isFollowed?: boolean;
    onToggleFollow?: () => void;
    originalLanguage?: string;
    genreIds?: number[];
}

interface Provider {
    provider_id: number;
    provider_name: string;
    logo_path: string;
}

interface ProvidersData {
    flatrate?: Provider[];
    rent?: Provider[];
    buy?: Provider[];
    link?: string;
}

interface MediaDetails {
    genres: { id: number; name: string }[];
    release_date?: string;
    first_air_date?: string;
    runtime?: number;
    episode_run_time?: number[];
    number_of_seasons?: number;
    tagline?: string;
    seasons?: {
        season_number: number;
        episode_count: number;
        name: string;
    }[];
    vote_average?: number;
    overview?: string;
    imdb_id?: string;
    original_language?: string;
    external_ids?: {
        imdb_id?: string;
        wikidata_id?: string;
        tvdb_id?: number;
    };
}

export default function MediaDetailsModal({
    visible, onClose, mediaType, tmdbId, initialData, addedAt, userRating, onRate,
    dbId, currentSeason = 0, currentEpisode = 0, onProgressChange, 
    notes = "", onNotesChange, isFollowed = false, onToggleFollow,
    originalLanguage, genreIds
}: MediaDetailsModalProps) {
    const [mounted, setMounted] = useState(false);
    useEffect(() => { setMounted(true); }, []);

    // Lock background page scroll when details modal is open
    useEffect(() => {
        if (visible) {
            const originalOverflow = document.body.style.overflow;
            document.body.style.overflow = 'hidden';
            return () => {
                document.body.style.overflow = originalOverflow;
            };
        }
    }, [visible]);
    const [details, setDetails] = useState<MediaDetails | null>(null);
    const [providers, setProviders] = useState<ProvidersData | null>(null);
    const [loading, setLoading] = useState(true);
    const [isEditingNotes, setIsEditingNotes] = useState(false);
    const [tempNotes, setTempNotes] = useState(notes);
    
    // Enforce Season 1 as the default minimum instead of Specials Season 0
    const activeSeason = currentSeason === 0 ? 1 : currentSeason;

    useEffect(() => {
        setTempNotes(notes || "");
    }, [notes, visible]);

    useEffect(() => {
        if (visible && tmdbId) {
            setLoading(true);
            Promise.all([
                api.get(`/media/${mediaType}/${tmdbId}/details`),
                api.get(`/media/${mediaType}/${tmdbId}/providers`)
            ]).then(([detailsRes, providersRes]) => {
                setDetails(detailsRes.data);
                setProviders(providersRes.data);
            }).catch(err => {
                console.error("Failed to fetch modal details", err);
            }).finally(() => {
                setLoading(false);
            });
        }
    }, [visible, mediaType, tmdbId]);

    if (!visible) return null;

    const posterUrl = initialData?.poster_path
        ? `https://image.tmdb.org/t/p/w780${initialData.poster_path}`
        : null;

    const year = details?.release_date
        ? new Date(details.release_date).getFullYear()
        : details?.first_air_date
            ? new Date(details.first_air_date).getFullYear()
            : 'Unknown Year';

    const getRuntime = () => {
        const time = details?.runtime || (details?.episode_run_time ? details.episode_run_time[0] : 0);
        if (!time) return null;
        const hours = Math.floor(time / 60);
        const minutes = time % 60;
        return hours > 0 ? `${hours}h ${minutes}m` : `${minutes}m`;
    };

    const formattedAddedDate = addedAt
        ? new Date(addedAt).toLocaleDateString(undefined, {
            year: 'numeric',
            month: 'long',
            day: 'numeric'
        })
        : null;

    // Combine all providers for simple display, or use just flatrate (streaming)
    const streamProviders = providers?.flatrate || [];

    const title = initialData?.title || '';

    const getProviderWatchUrl = (providerName: string, mediaTitle: string, fallbackLink?: string): string => {
        const q = encodeURIComponent(mediaTitle);
        const lower = providerName.toLowerCase();
        if (lower.includes('netflix')) return `https://www.netflix.com/search?q=${q}`;
        if (lower.includes('prime') || lower.includes('amazon')) return `https://www.primevideo.com/search/ref=atv_nb_sr?phrase=${q}`;
        if (lower.includes('hotstar') || lower.includes('jio')) return `https://www.hotstar.com/in/explore?search_query=${q}`;
        if (lower.includes('disney')) return `https://www.disneyplus.com/search?q=${q}`;
        if (lower.includes('hulu')) return `https://www.hulu.com/search?q=${q}`;
        if (lower.includes('max') || lower.includes('hbo')) return `https://play.max.com/search?q=${q}`;
        if (lower.includes('apple')) return `https://tv.apple.com/search?term=${q}`;
        if (lower.includes('crunchyroll')) return `https://www.crunchyroll.com/search?q=${q}`;
        if (lower.includes('sonyliv') || lower.includes('sony liv')) return `https://www.sonyliv.com/search/${q}`;
        if (lower.includes('zee5')) return `https://www.zee5.com/search?q=${q}`;
        if (lower.includes('paramount')) return `https://www.paramountplus.com/search/?q=${q}`;
        if (lower.includes('peacock')) return `https://www.peacocktv.com/watch/search?q=${q}`;
        if (lower.includes('mubi')) return `https://mubi.com/en/search?query=${q}`;
        return fallbackLink || `https://www.google.com/search?q=${encodeURIComponent(`watch ${mediaTitle} on ${providerName}`)}`;
    };
    const isAnime = Boolean(
        mediaType === 'anime' ||
        ((details?.original_language === 'ja' || originalLanguage === 'ja') &&
         (details?.genres?.some(g => g.id === 16 || g.name?.toLowerCase() === 'animation') || genreIds?.includes(16)))
    );

    const imdbId = details?.external_ids?.imdb_id || details?.imdb_id;
    const imdbUrl = imdbId
        ? `https://www.imdb.com/title/${imdbId}/`
        : `https://www.imdb.com/find/?q=${encodeURIComponent(title)}`;

    const malUrl = `https://myanimelist.net/anime.php?q=${encodeURIComponent(title)}&cat=anime`;
    const anilistUrl = `https://anilist.co/search/anime?search=${encodeURIComponent(title)}`;
    const tmdbUrl = `https://www.themoviedb.org/${mediaType === 'anime' ? 'tv' : mediaType}/${tmdbId}`;

    const handleBackdropClick = (e: React.MouseEvent) => {
        if (e.target === e.currentTarget) {
            onClose();
        }
    };

    const updateProgress = (seasonDelta: number, episodeDelta: number) => {
        if (!onProgressChange) return;
        
        // Enforce Season bounds based on TMDB details (min season is 1)
        const maxSeasons = details?.number_of_seasons || 999;
        const newSeason = Math.max(1, Math.min(maxSeasons, activeSeason + seasonDelta));
        
        // Enforce Episode bounds based on the target season's episode count
        const targetSeason = seasonDelta !== 0 ? newSeason : activeSeason;
        const currentSeasonData = details?.seasons?.find(s => s.season_number === targetSeason);
        const maxEpisodes = currentSeasonData ? currentSeasonData.episode_count : 999;
        const newEpisode = Math.max(0, Math.min(maxEpisodes, currentEpisode + episodeDelta));
        
        onProgressChange(newSeason, newEpisode);
    };

    if (!visible || !mounted) return null;

    return createPortal(
        <div className={styles.overlay} onClick={handleBackdropClick}>
            <div className={styles.modal}>
                <button className={styles.closeButton} onClick={onClose}>
                    <X size={20} />
                </button>

                <div className={styles.content}>
                    {/* Poster Side */}
                    <div className={styles.posterSide}>
                        {posterUrl ? (
                            <>
                                {/* Mobile Blurred Backdrop */}
                                <div className={styles.mobileBackdrop} style={{ backgroundImage: `url(${posterUrl})` }}></div>
                                <img src={posterUrl} alt={initialData?.title} className={styles.posterImage} />
                            </>
                        ) : (
                            <div className={styles.noPosterPlaceholder}>
                                <span>No Poster</span>
                            </div>
                        )}
                    </div>

                    {/* Info Side */}
                    <div className={styles.infoSide}>
                        <div className={styles.header}>
                            <h2 className={styles.title}>{initialData?.title}</h2>
                            {details?.tagline && <p style={{ fontStyle: 'italic', color: '#666', marginTop: 4 }}>{details.tagline}</p>}
                            {mediaType === 'tv' && onToggleFollow && (
                                <button
                                    onClick={onToggleFollow}
                                    className={`${styles.followBtn} ${isFollowed ? styles.followBtnActive : ''}`}
                                >
                                    <Zap size={14} fill={isFollowed ? 'currentColor' : 'none'} />
                                    {isFollowed ? 'On Radar (Tracking Releases)' : 'Add to Radar (Notify Releases)'}
                                </button>
                            )}
                        </div>

                        <div className={styles.metaRow}>
                            <span className={styles.year}>{year}</span>
                            <span className={styles.dot}></span>
                            <span className={styles.rating}>
                                <Star size={14} fill="currentColor" /> {((initialData?.vote_average || details?.vote_average || 0).toFixed(1))}
                            </span>

                            {/* Added Date (Watchlist Context) */}
                            {formattedAddedDate && (
                                <>
                                    <span className={styles.dot}></span>
                                    <span style={{ display: 'flex', alignItems: 'center', gap: 4, color: '#6b7280', fontSize: '0.85rem' }}>
                                        <Calendar size={14} /> Added {formattedAddedDate}
                                    </span>
                                </>
                            )}

                            {getRuntime() && (
                                <>
                                    <span className={styles.dot}></span>
                                    <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                                        <Clock size={14} /> {getRuntime()}
                                    </span>
                                </>
                            )}
                            <span className={styles.dot}></span>
                            <span style={{ textTransform: 'uppercase', fontSize: '0.75rem', fontWeight: 800 }}>
                                {mediaType === 'tv' ? 'TV Series' : 'Movie'}
                            </span>
                        </div>

                        <div className={styles.genres} style={{ marginBottom: '0.75rem' }}>
                            {details?.genres?.map(g => (
                                <span key={g.id} className={styles.genreTag}>{g.name}</span>
                            ))}
                        </div>

                        {/* External Database Links (IMDb, MAL, AniList, TMDB) */}
                        <div className={styles.externalLinksContainer}>
                            <span className={styles.externalLinksLabel}>Links:</span>
                            <div className={styles.externalLinksBadges}>
                                <a
                                    href={imdbUrl}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className={styles.extIconLink}
                                    title="IMDb"
                                    aria-label="View on IMDb"
                                >
                                    <ImdbLogo height={21} />
                                </a>

                                {isAnime && (
                                    <a
                                        href={malUrl}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className={styles.extIconLink}
                                        title="MyAnimeList"
                                        aria-label="Search on MyAnimeList"
                                    >
                                        <MalLogo height={21} />
                                    </a>
                                )}

                                {isAnime && (
                                    <a
                                        href={anilistUrl}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className={`${styles.extIconLink} ${styles.extAnilistIcon}`}
                                        title="AniList"
                                        aria-label="Search on AniList"
                                    >
                                        <AnilistLogo height={21} />
                                    </a>
                                )}

                                <a
                                    href={tmdbUrl}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className={styles.extIconLink}
                                    title="The Movie Database"
                                    aria-label="View on TMDB"
                                >
                                    <TmdbLogo height={21} />
                                </a>
                            </div>
                        </div>

                        {/* Rating & Progress Section */}
                        {(onRate || (mediaType === 'tv' && onProgressChange)) && (
                            <div className={styles.ratingProgressBox}>
                                {/* User Rating */}
                                {onRate && (
                                    <div className={styles.ratingBlock}>
                                        <span className={styles.label}>YOUR RATING</span>
                                        <StarRating rating={userRating || 0} onRatingChange={onRate} maxStars={10} />
                                    </div>
                                )}

                                {/* Separator */}
                                {(onRate && mediaType === 'tv' && onProgressChange) && (
                                    <div className={styles.ratingSeparator}></div>
                                )}

                                {/* Progress Tracking (TV Only) */}
                                {(mediaType === 'tv' && onProgressChange) && (
                                    <div className={styles.progressBlock}>
                                        <span className={styles.label}>PROGRESS</span>
                                        <div className={styles.progressControls}>

                                            {/* Season Control */}
                                            <div className={styles.controlGroup}>
                                                <span className={styles.controlLabel}>S</span>
                                                <div className={styles.capsule}>
                                                    <button className={styles.incButton} onClick={() => updateProgress(-1, 0)}><Minus size={12} /></button>
                                                    <input
                                                        type="number"
                                                        min="1"
                                                        value={activeSeason}
                                                        onChange={(e) => {
                                                            const val = parseInt(e.target.value) || 1;
                                                            const maxS = details?.number_of_seasons || 999;
                                                            onProgressChange(Math.max(1, Math.min(maxS, val)), currentEpisode);
                                                        }}
                                                        className={`${styles.noSpinner} ${styles.numberInput}`}
                                                    />
                                                    <button className={styles.incButton} onClick={() => updateProgress(1, 0)}><Plus size={12} /></button>
                                                </div>
                                            </div>

                                            {/* Episode Control */}
                                            <div className={styles.controlGroup}>
                                                <span className={styles.controlLabel}>E</span>
                                                <div className={styles.capsule}>
                                                    <button className={styles.incButton} onClick={() => updateProgress(0, -1)}><Minus size={12} /></button>
                                                    <input
                                                        type="number"
                                                        min="0"
                                                        value={currentEpisode}
                                                        onChange={(e) => {
                                                            const val = parseInt(e.target.value) || 0;
                                                            const currentSeasonData = details?.seasons?.find(s => s.season_number === activeSeason);
                                                            const maxE = currentSeasonData ? currentSeasonData.episode_count : 999;
                                                            onProgressChange(activeSeason, Math.max(0, Math.min(maxE, val)));
                                                        }}
                                                        className={`${styles.noSpinner} ${styles.numberInput}`}
                                                    />
                                                    <button className={styles.incButton} onClick={() => updateProgress(0, 1)}><Plus size={12} /></button>
                                                </div>

                                                {(() => {
                                                    const currentSeasonData = details?.seasons?.find(s => s.season_number === activeSeason);
                                                    if (currentSeasonData) {
                                                        return (
                                                            <span className={styles.totalEpisodes}>
                                                                / {currentSeasonData.episode_count}
                                                            </span>
                                                        );
                                                    }
                                                    return null;
                                                })()}
                                            </div>
                                        </div>
                                        <div className={styles.totalSeasons}>
                                            Total: {details?.number_of_seasons || 0} Seasons
                                        </div>
                                    </div>
                                )}
                            </div>
                        )}

                        <div className={styles.sectionTitle}>SYNOPSIS</div>
                        <p className={styles.synopsis}>
                            {initialData?.overview || details?.overview || "No synopsis available."}
                        </p>

                        <div className={styles.providersSection}>
                            <div className={styles.sectionTitle}>WHERE TO WATCH (STREAMING)</div>
                            {loading ? (
                                <p style={{ color: 'var(--muted-foreground)', fontSize: '0.9rem' }}>Checking availability...</p>
                            ) : streamProviders.length > 0 ? (
                                <div className={styles.providersList}>
                                    {streamProviders.map(p => (
                                        <a
                                            key={p.provider_id}
                                            href={getProviderWatchUrl(p.provider_name, title, providers?.link)}
                                            target="_blank"
                                            rel="noopener noreferrer"
                                            className={styles.provider}
                                            title={`Watch ${title} on ${p.provider_name}`}
                                        >
                                            <img
                                                src={`https://image.tmdb.org/t/p/original${p.logo_path}`}
                                                alt={p.provider_name}
                                                className={styles.providerLogo}
                                            />
                                            <span className={styles.providerName}>{p.provider_name}</span>
                                        </a>
                                    ))}
                                </div>
                            ) : (
                                <p className={styles.noProviders}>
                                    Currently not available for streaming in your region.
                                    {providers?.link && <a href={providers.link} target="_blank" rel="noopener noreferrer" style={{ marginLeft: 6, color: '#0070f3' }}>Check options</a>}
                                </p>
                            )}
                        </div>

                        {/* Notes Section */}
                        {onNotesChange && (
                            <div className={styles.providersSection} style={{ marginTop: '1.5rem' }}>
                                <div className={styles.sectionTitle} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
                                    PERSONAL NOTES
                                    <button 
                                        className={styles.notesEditBtn}
                                        onClick={() => {
                                            if (isEditingNotes) {
                                                onNotesChange(tempNotes);
                                            }
                                            setIsEditingNotes(!isEditingNotes);
                                        }}
                                        style={{ 
                                            background: 'none', border: 'none', color: 'var(--primary)', 
                                            fontSize: '0.8rem', cursor: 'pointer', fontWeight: 600 
                                        }}
                                    >
                                        {isEditingNotes ? 'Save' : notes ? 'Edit Note' : 'Add Note'}
                                    </button>
                                </div>
                                {isEditingNotes ? (
                                    <textarea
                                        value={tempNotes}
                                        onChange={(e) => setTempNotes(e.target.value)}
                                        placeholder="Add your personal notes here..."
                                        className={styles.notesTextarea}
                                        style={{
                                            width: '100%', minHeight: '80px', padding: '0.75rem',
                                            borderRadius: '8px', border: '1px solid var(--border)',
                                            background: 'var(--input-bg)', color: 'var(--foreground)',
                                            fontSize: '0.9rem', resize: 'vertical', marginTop: '0.5rem',
                                            fontFamily: 'inherit'
                                        }}
                                    />
                                ) : (
                                    notes ? (
                                        <p className={styles.synopsis} style={{ fontStyle: 'italic', color: 'var(--muted-foreground)', marginBottom: 0 }}>
                                            {notes}
                                        </p>
                                    ) : (
                                        <p style={{ fontStyle: 'italic', color: 'var(--muted-foreground)', fontSize: '0.9rem', margin: 0 }}>
                                            No personal notes added yet.
                                        </p>
                                    )
                                )}
                            </div>
                        )}
                    </div>
                </div>
            </div>
        </div>,
        document.body
    );
}
