'use client';

import React, { useState, useEffect } from 'react';
import { useTheme } from '@/context/ThemeContext';

const SERVICE_DOMAINS: Record<string, string> = {
    'netflix': 'netflix.com',
    'amazon prime video': 'primevideo.com',
    'prime video': 'primevideo.com',
    'amazon prime': 'primevideo.com',
    'disney plus': 'disneyplus.com',
    'disney+': 'disneyplus.com',
    'disney+ hotstar': 'hotstar.com',
    'jiohotstar': 'hotstar.com',
    'hotstar': 'hotstar.com',
    'spotify': 'spotify.com',
    'hulu': 'hulu.com',
    'hulu japan': 'hulu.jp',
    'max': 'max.com',
    'hbo': 'max.com',
    'apple tv+': 'apple.com',
    'apple tv': 'apple.com',
    'apple': 'apple.com',
    'youtube premium': 'youtube.com',
    'youtube': 'youtube.com',
    'peacock': 'peacocktv.com',
    'paramount+': 'paramountplus.com',
    'paramount': 'paramountplus.com',
    'crunchyroll': 'crunchyroll.com',
    'zee5': 'zee5.com',
    'sonyliv': 'sonyliv.com',
    'abema': 'abema.tv',
    'abema premium': 'abema.tv',
    'fancode': 'fancode.com',
    'mubi': 'mubi.com',
    'hoichoi': 'hoichoi.tv',
    'sun nxt': 'sunnxt.com',
    'discovery+': 'discoveryplus.com',
    'lionsgate play': 'lionsgateplay.com'
};

const SIMPLE_ICONS_SLUGS: Record<string, string> = {
    'spotify': 'spotify',
    'youtube premium': 'youtube',
    'youtube': 'youtube',
    'netflix': 'netflix',
    'crunchyroll': 'crunchyroll',
    'apple tv+': 'appletv',
    'apple tv': 'appletv',
    'apple music': 'applemusic',
    'apple': 'apple',
    'hbo': 'hbo',
    'max': 'hbo',
    'playstation': 'playstation',
    'twitch': 'twitch',
    'audible': 'audible',
};

const DARK_MODE_WHITE_SLUGS = new Set(['appletv', 'apple', 'hbo', 'playstation']);

const getSimpleIconUrl = (name: string, isDark: boolean): string | null => {
    if (!name) return null;
    const lower = name.toLowerCase().trim();
    for (const [key, slug] of Object.entries(SIMPLE_ICONS_SLUGS)) {
        if (lower === key || lower.includes(key)) {
            const colorSuffix = isDark && DARK_MODE_WHITE_SLUGS.has(slug) ? '/ffffff' : '';
            return `https://cdn.simpleicons.org/${slug}${colorSuffix}`;
        }
    }
    return null;
};

const getFaviconUrl = (name: string): string | null => {
    if (!name) return null;
    const lower = name.toLowerCase().trim();

    for (const [key, domain] of Object.entries(SERVICE_DOMAINS)) {
        if (lower.includes(key) || key.includes(lower)) {
            return `https://www.google.com/s2/favicons?sz=128&domain=${domain}`;
        }
    }

    return null;
};

const FALLBACK_GRADIENTS = [
    'linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%)',
    'linear-gradient(135deg, #3b82f6 0%, #06b6d4 100%)',
    'linear-gradient(135deg, #10b981 0%, #0d9488 100%)',
    'linear-gradient(135deg, #f43f5e 0%, #ec4899 100%)',
    'linear-gradient(135deg, #f59e0b 0%, #ea580c 100%)',
    'linear-gradient(135deg, #8b5cf6 0%, #d946ef 100%)',
];

const getGradientForName = (str: string) => {
    let hash = 0;
    for (let i = 0; i < str.length; i++) {
        hash = str.charCodeAt(i) + ((hash << 5) - hash);
    }
    return FALLBACK_GRADIENTS[Math.abs(hash) % FALLBACK_GRADIENTS.length];
};

const getInitials = (name: string) => {
    const words = name.trim().split(/\s+/).filter(Boolean);
    if (words.length >= 2) {
        return (words[0][0] + words[1][0]).toUpperCase();
    }
    return name.trim().charAt(0).toUpperCase() || '?';
};

interface ServiceIconProps {
    name: string;
    logoUrl?: string;
    className?: string;
    style?: React.CSSProperties;
    fallbackClassName?: string;
}

export const ServiceIcon: React.FC<ServiceIconProps> = ({ name, logoUrl: propLogoUrl, className, style, fallbackClassName }) => {
    const { theme } = useTheme();
    const simpleIconUrl = getSimpleIconUrl(name, theme === 'dark');
    const isLowResFavicon = propLogoUrl?.includes('google.com/s2/favicons');
    const primaryUrl = (!propLogoUrl || isLowResFavicon)
        ? (simpleIconUrl || propLogoUrl || getFaviconUrl(name))
        : propLogoUrl;
    const secondaryUrl = primaryUrl === simpleIconUrl ? (propLogoUrl || getFaviconUrl(name)) : null;

    const [stage, setStage] = useState<'primary' | 'secondary' | 'fallback'>('primary');

    useEffect(() => {
        setStage('primary');
    }, [primaryUrl]);

    const activeUrl = stage === 'primary' ? primaryUrl : stage === 'secondary' ? secondaryUrl : null;

    const advanceFallback = () => {
        if (stage === 'primary' && secondaryUrl) {
            setStage('secondary');
        } else {
            setStage('fallback');
        }
    };

    if (stage === 'fallback' || !activeUrl) {
        return (
            <div
                className={fallbackClassName}
                style={{
                    background: getGradientForName(name),
                    color: '#ffffff',
                    fontWeight: 700,
                    letterSpacing: '-0.02em',
                    border: '1px solid rgba(255, 255, 255, 0.16)',
                    boxShadow: '0 2px 8px rgba(0, 0, 0, 0.18)',
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    flexShrink: 0,
                    userSelect: 'none',
                    ...style
                }}
                aria-label={`${name} logo`}
            >
                {getInitials(name)}
            </div>
        );
    }

    return (
        <img
            src={activeUrl}
            alt={`${name} logo`}
            className={className}
            style={{
                display: 'inline-block',
                flexShrink: 0,
                ...style
            }}
            onLoad={(e) => {
                // Reject 16x16 default globe favicons so custom services use the crisp monogram badge
                if (e.currentTarget.naturalWidth > 0 && e.currentTarget.naturalWidth <= 16) {
                    advanceFallback();
                }
            }}
            onError={advanceFallback}
        />
    );
};

export default ServiceIcon;

