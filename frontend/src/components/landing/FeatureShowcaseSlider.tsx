'use client';

import React, { useState, useEffect, useRef } from 'react';
import Image from 'next/image';
import { ChevronLeft, ChevronRight } from 'lucide-react';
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
    const [cycleKey, setCycleKey] = useState(0);
    const containerRef = useRef<HTMLDivElement | null>(null);
    const pointerStartX = useRef<number | null>(null);

    const slideCount = slides.length;
    const safeIndex = slideCount > 0 ? activeIndex % slideCount : 0;
    const activeSlide = slides[safeIndex];
    const hasMultiple = slideCount > 1;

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
        if (!hasMultiple) return;
        if (e.button !== 0 && e.pointerType === 'mouse') return;
        pointerStartX.current = e.clientX;
    };

    const handlePointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
        if (!hasMultiple || pointerStartX.current === null) return;
        const delta = e.clientX - pointerStartX.current;
        pointerStartX.current = null;
        if (delta < -45) {
            goToSlide(safeIndex + 1);
        } else if (delta > 45) {
            goToSlide(safeIndex - 1);
        }
    };

    if (!slideCount) return null;

    return (
        <div
            ref={containerRef}
            className={`${styles.viewer} ${variant === 'wide' ? styles.viewerWide : ''} ${isHovered ? styles.viewerHovered : ''}`}
            onMouseEnter={() => setIsHovered(true)}
            onMouseLeave={() => setIsHovered(false)}
        >
            <div
                className={styles.stage}
                onPointerDown={handlePointerDown}
                onPointerUp={handlePointerUp}
                onPointerCancel={() => { pointerStartX.current = null; }}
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
                                className={styles.slideImage}
                                priority={priorityFirst && idx === 0}
                                draggable={false}
                            />
                        </div>
                    ))}
                </div>

                {hasMultiple && (
                    <>
                        <button
                            type="button"
                            className={`${styles.navArrow} ${styles.navArrowPrev}`}
                            aria-label="Previous screenshot"
                            onClick={() => goToSlide(safeIndex - 1)}
                        >
                            <ChevronLeft size={18} />
                        </button>
                        <button
                            type="button"
                            className={`${styles.navArrow} ${styles.navArrowNext}`}
                            aria-label="Next screenshot"
                            onClick={() => goToSlide(safeIndex + 1)}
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
                                    {isActive && isInView && (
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
    );
}
