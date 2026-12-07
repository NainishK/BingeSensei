'use client';

import React, { useState, useEffect, useRef } from 'react';
import Image from 'next/image';
import { ChevronLeft, ChevronRight, Maximize2, X, ZoomIn, ZoomOut, RotateCcw } from 'lucide-react';
import styles from './FeatureShowcaseSlider.module.css';

export interface ShowcaseSlide {
    src: string;
    alt: string;
    label: string;
    caption?: string;
}

interface FeatureShowcaseSliderProps {
    slides: ShowcaseSlide[];
    priorityFirst?: boolean;
    variant?: 'default' | 'wide';
}

export default function FeatureShowcaseSlider({
    slides,
    priorityFirst = false,
    variant = 'default',
}: FeatureShowcaseSliderProps) {
    const [activeIndex, setActiveIndex] = useState(0);
    const [isHovered, setIsHovered] = useState(false);
    const [isInView, setIsInView] = useState(false);
    const [lightboxOpen, setLightboxOpen] = useState(false);
    const [zoom, setZoom] = useState(1);
    const [cycleKey, setCycleKey] = useState(0);
    const containerRef = useRef<HTMLDivElement | null>(null);
    const pointerStartX = useRef<number | null>(null);
    const didSwipeRef = useRef(false);
    const pinchStartDistRef = useRef<number | null>(null);
    const pinchStartZoomRef = useRef<number>(1);

    const slideCount = slides.length;
    const safeIndex = slideCount > 0 ? activeIndex % slideCount : 0;
    const activeSlide = slides[safeIndex];
    const hasMultiple = slideCount > 1;

    useEffect(() => {
        if (!lightboxOpen) {
            setZoom(1);
            return;
        }
        const prevOverflow = document.body.style.overflow;
        document.body.style.overflow = 'hidden';
        const onKeyDown = (e: KeyboardEvent) => {
            if (e.key === 'Escape') {
                setLightboxOpen(false);
            } else if (e.key === '+' || e.key === '=') {
                setZoom((z) => Math.min(3, +(z + 0.5).toFixed(1)));
            } else if (e.key === '-') {
                setZoom((z) => Math.max(1, +(z - 0.5).toFixed(1)));
            } else if (e.key === '0') {
                setZoom(1);
            } else if (e.key === 'ArrowRight' && hasMultiple) {
                setActiveIndex((prev) => (prev + 1) % slideCount);
                setZoom(1);
                setCycleKey((k) => k + 1);
            } else if (e.key === 'ArrowLeft' && hasMultiple) {
                setActiveIndex((prev) => (prev - 1 + slideCount) % slideCount);
                setZoom(1);
                setCycleKey((k) => k + 1);
            }
        };
        window.addEventListener('keydown', onKeyDown);
        return () => {
            document.body.style.overflow = prevOverflow;
            window.removeEventListener('keydown', onKeyDown);
        };
    }, [lightboxOpen, hasMultiple, slideCount]);

    useEffect(() => {
        const el = containerRef.current;
        if (!el || typeof IntersectionObserver === 'undefined') {
            setIsInView(true);
            return;
        }
        const observer = new IntersectionObserver(
            ([entry]) => setIsInView(entry.isIntersecting),
            { threshold: 0.25 }
        );
        observer.observe(el);
        return () => observer.disconnect();
    }, []);

    const goToSlide = (nextIdx: number) => {
        if (!hasMultiple) return;
        const wrapped = (nextIdx + slideCount) % slideCount;
        setActiveIndex(wrapped);
        setCycleKey((k) => k + 1);
    };

    const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
        didSwipeRef.current = false;
        if (e.button !== 0 && e.pointerType === 'mouse') return;
        pointerStartX.current = e.clientX;
    };

    const handlePointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
        if (pointerStartX.current === null) return;
        const delta = e.clientX - pointerStartX.current;
        pointerStartX.current = null;
        if (hasMultiple && delta < -45) {
            didSwipeRef.current = true;
            goToSlide(safeIndex + 1);
        } else if (hasMultiple && delta > 45) {
            didSwipeRef.current = true;
            goToSlide(safeIndex - 1);
        } else if (Math.abs(delta) >= 10) {
            didSwipeRef.current = true;
        }
    };

    const handleStageClick = () => {
        if (didSwipeRef.current) {
            didSwipeRef.current = false;
            return;
        }
        setLightboxOpen(true);
    };

    const getTouchDistance = (touches: React.TouchList) => {
        const dx = touches[0].clientX - touches[1].clientX;
        const dy = touches[0].clientY - touches[1].clientY;
        return Math.hypot(dx, dy);
    };

    const handleLightboxTouchStart = (e: React.TouchEvent<HTMLDivElement>) => {
        if (e.touches.length === 2) {
            pinchStartDistRef.current = getTouchDistance(e.touches);
            pinchStartZoomRef.current = zoom;
        }
    };

    const handleLightboxTouchMove = (e: React.TouchEvent<HTMLDivElement>) => {
        if (e.touches.length === 2 && pinchStartDistRef.current) {
            e.preventDefault();
            const dist = getTouchDistance(e.touches);
            const scale = dist / pinchStartDistRef.current;
            const nextZoom = Math.min(3, Math.max(1, +(pinchStartZoomRef.current * scale).toFixed(2)));
            setZoom(nextZoom);
        }
    };

    const handleLightboxTouchEnd = (e: React.TouchEvent<HTMLDivElement>) => {
        if (e.touches.length < 2) {
            pinchStartDistRef.current = null;
        }
    };

    if (!slideCount) return null;

    return (
        <>
            <div
                ref={containerRef}
                className={`${styles.viewer} ${variant === 'wide' ? styles.viewerWide : ''} ${(isHovered || lightboxOpen) ? styles.viewerHovered : ''}`}
                onMouseEnter={() => setIsHovered(true)}
                onMouseLeave={() => setIsHovered(false)}
            >
                <div
                    className={styles.stage}
                    onPointerDown={handlePointerDown}
                    onPointerUp={handlePointerUp}
                    onPointerCancel={() => { pointerStartX.current = null; }}
                    onClick={handleStageClick}
                    role="button"
                    tabIndex={0}
                    aria-label={`Expand ${activeSlide?.label || 'screenshot'}`}
                    onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            setLightboxOpen(true);
                        }
                    }}
                >
                    <div
                        className={styles.track}
                        style={{ transform: `translate3d(-${safeIndex * 100}%, 0, 0)` }}
                    >
                        {slides.map((slide, idx) => (
                            <div key={`${slide.src}-${idx}`} className={styles.slide}>
                                <Image
                                    src={slide.src}
                                    alt={slide.alt}
                                    width={1280}
                                    height={800}
                                    sizes={variant === 'wide' ? '(max-width: 1100px) 100vw, 1040px' : '(max-width: 900px) 100vw, 760px'}
                                    quality={82}
                                    className={styles.slideImage}
                                    priority={priorityFirst && idx === 0}
                                    draggable={false}
                                />
                            </div>
                        ))}
                    </div>

                    <button
                        type="button"
                        className={styles.expandBtn}
                        aria-label="Expand screenshot"
                        onClick={(e) => {
                            e.stopPropagation();
                            setLightboxOpen(true);
                        }}
                    >
                        <Maximize2 size={14} />
                        <span>Expand</span>
                    </button>

                    {hasMultiple && (
                        <>
                            <button
                                type="button"
                                className={`${styles.navArrow} ${styles.navArrowPrev}`}
                                aria-label="Previous screenshot"
                                onClick={(e) => {
                                    e.stopPropagation();
                                    goToSlide(safeIndex - 1);
                                }}
                            >
                                <ChevronLeft size={18} />
                            </button>
                            <button
                                type="button"
                                className={`${styles.navArrow} ${styles.navArrowNext}`}
                                aria-label="Next screenshot"
                                onClick={(e) => {
                                    e.stopPropagation();
                                    goToSlide(safeIndex + 1);
                                }}
                            >
                                <ChevronRight size={18} />
                            </button>
                        </>
                    )}
                </div>

                {hasMultiple && (
                    <div className={styles.controlsBar}>
                        <div className={styles.tabRow} role="tablist" aria-label="Feature screens">
                            {slides.map((slide, idx) => {
                                const isActive = idx === safeIndex;
                                return (
                                    <button
                                        key={`${slide.label}-${idx}`}
                                        type="button"
                                        role="tab"
                                        aria-selected={isActive}
                                        className={`${styles.tabBtn} ${isActive ? styles.tabBtnActive : ''}`}
                                        onClick={() => goToSlide(idx)}
                                    >
                                        <span className={styles.tabIndex}>0{idx + 1}</span>
                                        <span className={styles.tabLabel}>{slide.label}</span>
                                        {isActive && isInView && !lightboxOpen && (
                                            <span
                                                key={`bar-${safeIndex}-${cycleKey}`}
                                                aria-hidden="true"
                                                className={styles.tabProgress}
                                                onAnimationEnd={() => goToSlide(safeIndex + 1)}
                                            />
                                        )}
                                    </button>
                                );
                            })}
                        </div>
                        {activeSlide?.caption && (
                            <p className={styles.caption}>{activeSlide.caption}</p>
                        )}
                    </div>
                )}
            </div>

            {lightboxOpen && activeSlide && (
                <div
                    className={styles.lightboxOverlay}
                    onClick={() => setLightboxOpen(false)}
                    role="dialog"
                    aria-modal="true"
                    aria-label={activeSlide.alt}
                >
                    <div className={styles.lightboxDialog} onClick={(e) => e.stopPropagation()}>
                        <div className={styles.lightboxTop}>
                            <div className={styles.lightboxMeta}>
                                <span className={styles.lightboxTitle}>
                                    0{safeIndex + 1} · {activeSlide.label}
                                </span>
                                {activeSlide.caption && (
                                    <p className={styles.lightboxCaption}>{activeSlide.caption}</p>
                                )}
                            </div>
                            <div className={styles.lightboxActions}>
                                <button
                                    type="button"
                                    className={styles.lightboxActionBtn}
                                    onClick={() => setZoom((z) => Math.max(1, +(z - 0.5).toFixed(1)))}
                                    disabled={zoom <= 1}
                                    aria-label="Zoom out"
                                    title="Zoom out (-)"
                                >
                                    <ZoomOut size={16} />
                                </button>
                                <span className={styles.lightboxZoomLabel}>{Math.round(zoom * 100)}%</span>
                                <button
                                    type="button"
                                    className={styles.lightboxActionBtn}
                                    onClick={() => setZoom((z) => Math.min(3, +(z + 0.5).toFixed(1)))}
                                    disabled={zoom >= 3}
                                    aria-label="Zoom in"
                                    title="Zoom in (+)"
                                >
                                    <ZoomIn size={16} />
                                </button>
                                {zoom > 1 && (
                                    <button
                                        type="button"
                                        className={styles.lightboxActionBtn}
                                        onClick={() => setZoom(1)}
                                        aria-label="Reset zoom"
                                        title="Reset zoom (0)"
                                    >
                                        <RotateCcw size={15} />
                                    </button>
                                )}
                                <button
                                    type="button"
                                    className={styles.lightboxClose}
                                    onClick={() => setLightboxOpen(false)}
                                    aria-label="Close expanded screenshot"
                                >
                                    <X size={18} />
                                </button>
                            </div>
                        </div>

                        <div
                            className={`${styles.lightboxBody} ${zoom > 1 ? styles.lightboxBodyZoomed : ''}`}
                            onTouchStart={handleLightboxTouchStart}
                            onTouchMove={handleLightboxTouchMove}
                            onTouchEnd={handleLightboxTouchEnd}
                            onTouchCancel={handleLightboxTouchEnd}
                        >
                            <img
                                src={activeSlide.src}
                                alt={activeSlide.alt}
                                className={`${styles.lightboxImage} ${zoom > 1 ? styles.lightboxImageZoomed : ''}`}
                                style={zoom > 1 ? { width: `${zoom * 100}%` } : undefined}
                                onDoubleClick={() => setZoom((z) => (z > 1 ? 1 : 2))}
                                title={zoom > 1 ? 'Double-click to reset zoom' : 'Double-click to zoom 2x'}
                            />
                            {hasMultiple && zoom === 1 && (
                                <>
                                    <button
                                        type="button"
                                        className={`${styles.lightboxNav} ${styles.lightboxNavPrev}`}
                                        onClick={() => goToSlide(safeIndex - 1)}
                                        aria-label="Previous screenshot"
                                    >
                                        <ChevronLeft size={22} />
                                    </button>
                                    <button
                                        type="button"
                                        className={`${styles.lightboxNav} ${styles.lightboxNavNext}`}
                                        onClick={() => goToSlide(safeIndex + 1)}
                                        aria-label="Next screenshot"
                                    >
                                        <ChevronRight size={22} />
                                    </button>
                                </>
                            )}
                        </div>
                    </div>
                </div>
            )}
        </>
    );
}
