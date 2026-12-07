/**
 * Build a direct streaming-service search URL for a title, falling back to
 * TMDB's regional provider link or a web search for unsupported services.
 */
export function getProviderWatchUrl(
    providerName: string,
    mediaTitle: string,
    fallbackLink?: string
): string {
    const q = encodeURIComponent(mediaTitle);
    const lower = (providerName || '').toLowerCase();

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
}
