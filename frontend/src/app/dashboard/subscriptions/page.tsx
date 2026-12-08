'use client';

import { useEffect, useState, useRef } from 'react';
import api from '@/lib/api';
import styles from './subscriptions.module.css';
import { Subscription, Service, Plan } from '@/lib/types';
import { Plus, Loader2, Search, Filter, Edit2, Trash2, Calendar, FileText, DollarSign, RefreshCw, Info, ChevronDown, ChevronLeft, ChevronRight } from 'lucide-react';
import { useRecommendations } from '@/context/RecommendationsContext';
import { formatCurrency, getCurrencySymbol, COUNTRY_CURRENCY_MAP } from '@/lib/currency';
import DatePicker from "react-datepicker";
import "react-datepicker/dist/react-datepicker.css";
import { ServiceIcon } from '@/components/ServiceIcon';
import CustomSelect from '@/components/CustomSelect';
import { SubscriptionsSkeleton } from '@/components/SkeletonLoader';

const DATE_MONTHS = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December'
];

function daysUntilBillingDate(billingDate: string): number {
    const [year, month, day] = billingDate.split('-').map(Number);
    const today = new Date();
    const billingDayUtc = Date.UTC(year, month - 1, day);
    const todayUtc = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
    return Math.round((billingDayUtc - todayUtc) / (1000 * 60 * 60 * 24));
}

interface SubFilterOption<T> {
    value: T;
    label: string;
    dotClass?: string;
    triggerClass?: string;
}

function CustomSubFilterDropdown<T extends string>({
    label,
    value,
    onChange,
    options
}: {
    label: string;
    value: T;
    onChange: (val: T) => void;
    options: SubFilterOption<T>[];
}) {
    const [isOpen, setIsOpen] = useState(false);
    const dropdownRef = useRef<HTMLDivElement>(null);

    const activeOption = options.find(o => o.value === value) || options[0];

    useEffect(() => {
        const handleClickOutside = (event: MouseEvent) => {
            if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
                setIsOpen(false);
            }
        };
        document.addEventListener('mousedown', handleClickOutside);
        return () => document.removeEventListener('mousedown', handleClickOutside);
    }, []);

    return (
        <div className={styles.customDropdownContainer} ref={dropdownRef}>
            <button
                type="button"
                className={`${styles.customDropdownTrigger} ${activeOption.triggerClass || ''}`}
                onClick={() => setIsOpen(!isOpen)}
            >
                <div className={styles.triggerContent}>
                    {activeOption.dotClass && <span className={`${styles.statusDot} ${activeOption.dotClass}`} />}
                    <span className={styles.triggerLabel}>{label}:</span>
                    <span className={styles.triggerText}>{activeOption.label}</span>
                </div>
                <ChevronDown size={14} className={`${styles.dropdownChevron} ${isOpen ? styles.chevronOpen : ''}`} />
            </button>

            {isOpen && (
                <div className={styles.customDropdownMenu}>
                    {options.map((opt) => (
                        <div
                            key={opt.value}
                            className={`${styles.customDropdownItem} ${opt.value === value ? styles.selectedItem : ''}`}
                            onClick={() => {
                                onChange(opt.value);
                                setIsOpen(false);
                            }}
                        >
                            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                                {opt.dotClass && <span className={`${styles.statusDot} ${opt.dotClass}`} />}
                                <span>{opt.label}</span>
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}

function CustomDatePickerHeader({
    date,
    changeYear,
    changeMonth,
    decreaseMonth,
    increaseMonth,
    prevMonthButtonDisabled,
    nextMonthButtonDisabled
}: {
    date: Date;
    changeYear: (year: number) => void;
    changeMonth: (month: number) => void;
    decreaseMonth: () => void;
    increaseMonth: () => void;
    prevMonthButtonDisabled: boolean;
    nextMonthButtonDisabled: boolean;
}) {
    const [monthOpen, setMonthOpen] = useState(false);
    const [yearOpen, setYearOpen] = useState(false);
    const headerRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        const handleClickOutside = (e: MouseEvent) => {
            if (headerRef.current && !headerRef.current.contains(e.target as Node)) {
                setMonthOpen(false);
                setYearOpen(false);
            }
        };
        document.addEventListener('mousedown', handleClickOutside);
        return () => document.removeEventListener('mousedown', handleClickOutside);
    }, []);

    const currentSelectedYear = date.getFullYear();
    const minYear = Math.min(new Date().getFullYear() - 1, currentSelectedYear);
    const maxYear = Math.max(new Date().getFullYear() + 10, currentSelectedYear);
    const yearOptions = Array.from({ length: maxYear - minYear + 1 }, (_, i) => minYear + i);

    return (
        <div className={styles.datePickerCustomHeader} ref={headerRef}>
            <button
                type="button"
                onClick={() => {
                    setMonthOpen(false);
                    setYearOpen(false);
                    decreaseMonth();
                }}
                disabled={prevMonthButtonDisabled}
                className={styles.datePickerNavBtn}
                aria-label="Previous month"
            >
                <ChevronLeft size={16} />
            </button>

            <div className={styles.datePickerSelectsRow}>
                {/* Custom Month Picker */}
                <div className={styles.datePickerDropdownWrapper}>
                    <button
                        type="button"
                        className={`${styles.datePickerHeaderBtn} ${monthOpen ? styles.datePickerHeaderBtnActive : ''}`}
                        onClick={() => {
                            setMonthOpen(!monthOpen);
                            setYearOpen(false);
                        }}
                    >
                        <span>{DATE_MONTHS[date.getMonth()]}</span>
                        <ChevronDown size={13} className={monthOpen ? styles.rotateChevron : ''} />
                    </button>

                    {monthOpen && (
                        <div className={styles.datePickerCustomMenu}>
                            {DATE_MONTHS.map((monthName, idx) => {
                                const isSelected = date.getMonth() === idx;
                                return (
                                    <button
                                        key={monthName}
                                        type="button"
                                        className={`${styles.datePickerMenuItem} ${isSelected ? styles.datePickerMenuItemSelected : ''}`}
                                        onClick={() => {
                                            changeMonth(idx);
                                            setMonthOpen(false);
                                        }}
                                    >
                                        {monthName}
                                    </button>
                                );
                            })}
                        </div>
                    )}
                </div>

                {/* Custom Year Picker */}
                <div className={styles.datePickerDropdownWrapper}>
                    <button
                        type="button"
                        className={`${styles.datePickerHeaderBtn} ${yearOpen ? styles.datePickerHeaderBtnActive : ''}`}
                        onClick={() => {
                            setYearOpen(!yearOpen);
                            setMonthOpen(false);
                        }}
                    >
                        <span>{date.getFullYear()}</span>
                        <ChevronDown size={13} className={yearOpen ? styles.rotateChevron : ''} />
                    </button>

                    {yearOpen && (
                        <div className={styles.datePickerCustomMenu}>
                            {yearOptions.map((yr) => {
                                const isSelected = date.getFullYear() === yr;
                                return (
                                    <button
                                        key={yr}
                                        type="button"
                                        className={`${styles.datePickerMenuItem} ${isSelected ? styles.datePickerMenuItemSelected : ''}`}
                                        onClick={() => {
                                            changeYear(yr);
                                            setYearOpen(false);
                                        }}
                                    >
                                        {yr}
                                    </button>
                                );
                            })}
                        </div>
                    )}
                </div>
            </div>

            <button
                type="button"
                onClick={() => {
                    setMonthOpen(false);
                    setYearOpen(false);
                    increaseMonth();
                }}
                disabled={nextMonthButtonDisabled}
                className={styles.datePickerNavBtn}
                aria-label="Next month"
            >
                <ChevronRight size={16} />
            </button>
        </div>
    );
}

export default function SubscriptionsPage() {
    const { refreshRecommendations } = useRecommendations();
    const [subscriptions, setSubscriptions] = useState<Subscription[]>([]);
    const [services, setServices] = useState<Service[]>([]);
    const [plans, setPlans] = useState<Plan[]>([]);
    const [loading, setLoading] = useState(true);
    const [userCountry, setUserCountry] = useState('US');

    // Mobile & Desktop Filter State
    const [viewMode, setViewMode] = useState<'list' | 'add'>('list');
    const [isMobile, setIsMobile] = useState(false);
    const [filterCategory, setFilterCategory] = useState<'ALL' | 'OTT' | 'OTHER'>('ALL');
    const [filterStatus, setFilterStatus] = useState<'ALL' | 'OVERDUE' | 'DUE_SOON' | 'ACTIVE'>('ALL');

    // Editing State
    const [isEditing, setIsEditing] = useState(false);
    const [editSubId, setEditSubId] = useState<number | null>(null);

    // Modal State
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [subToDelete, setSubToDelete] = useState<Subscription | null>(null);

    // Form State
    const [selectedServiceId, setSelectedServiceId] = useState<number | 'custom' | ''>('');
    const [selectedPlanId, setSelectedPlanId] = useState<number | ''>('');
    const [newSub, setNewSub] = useState({
        service_name: '',
        cost: 0,
        currency: 'USD',
        billing_cycle: 'monthly',
        category: 'OTT',
        start_date: new Date().toISOString().split('T')[0],
        next_billing_date: new Date().toISOString().split('T')[0],
    });

    const dateInputRef = useRef<HTMLInputElement>(null);

    useEffect(() => {
        // 1. Instantly load cached subscriptions if available and matching user country (<50ms)
        try {
            const cached = localStorage.getItem('binge_subs_cache');
            if (cached) {
                const parsed = JSON.parse(cached);
                // Only use cache if it matches current region to prevent currency mismatch
                if (parsed.subscriptions && parsed.userCountry === userCountry) {
                    setSubscriptions(parsed.subscriptions);
                    if (parsed.services) setServices(parsed.services);
                    setLoading(false);
                }
            }
        } catch (e) { /* ignore */ }

        fetchData();

        // Handle Resize
        const handleResize = () => {
            setIsMobile(window.innerWidth < 768);
        };
        handleResize(); // Initial check
        window.addEventListener('resize', handleResize);
        return () => window.removeEventListener('resize', handleResize);
    }, []);

    useEffect(() => {
        if (selectedServiceId && selectedServiceId !== 'custom') {
            fetchPlans(selectedServiceId as number);
            const service = services.find(s => s.id === Number(selectedServiceId));
            if (service) {
                setNewSub(prev => ({
                    ...prev,
                    service_name: service.name,
                    category: service.category || 'OTT'
                }));
            }
        } else {
            setPlans([]);
            setSelectedPlanId('');
        }
    }, [selectedServiceId, services]);

    useEffect(() => {
        if (selectedPlanId) {
            const plan = plans.find(p => p.id === Number(selectedPlanId));
            if (plan) {
                setNewSub(prev => ({
                    ...prev,
                    cost: plan.cost,
                    currency: plan.currency,
                    billing_cycle: plan.billing_cycle
                }));
            }
        }
    }, [selectedPlanId, plans]);

    const fetchData = async () => {
        try {
            // 1. Fetch User Profile First
            const profileRes = await api.get('/users/me/');
            const country = profileRes.data.country || 'US';
            setUserCountry(country);
            setNewSub(prev => ({ ...prev, currency: COUNTRY_CURRENCY_MAP[country] || 'USD' }));

            // 2. Fetch Subscriptions & Services for that Country
            const [subsRes, servicesRes] = await Promise.all([
                api.get('/subscriptions/', { params: { country } }),
                api.get(`/services/?country=${country}`)
            ]);

            setSubscriptions(subsRes.data);
            setServices(servicesRes.data);

            // Save fresh snapshot to cache
            localStorage.setItem('binge_subs_cache', JSON.stringify({
                subscriptions: subsRes.data,
                services: servicesRes.data,
                userCountry: country,
                timestamp: Date.now()
            }));

        } catch (error) {
            console.error('Failed to fetch data', error);
        } finally {
            setLoading(false);
        }
    };

    const fetchPlans = async (serviceId: number) => {
        try {
            const response = await api.get(`/services/${serviceId}/plans`);
            setPlans(response.data);
        } catch (error) {
            console.error('Failed to fetch plans', error);
        }
    };

    const fetchSubscriptions = async () => {
        try {
            const response = await api.get('/subscriptions/', { params: { country: userCountry } });
            setSubscriptions(response.data);
        } catch (error) {
            console.error('Failed to fetch subscriptions', error);
        }
    };

    const resetForm = () => {
        setNewSub({
            service_name: '',
            cost: 0,
            currency: 'USD',
            billing_cycle: 'monthly',
            category: 'OTT',
            start_date: new Date().toISOString().split('T')[0],
            next_billing_date: new Date().toISOString().split('T')[0],
        });
        setSelectedServiceId('');
        setSelectedPlanId('');
        setIsEditing(false);
        setEditSubId(null);
        if (isMobile) setViewMode('list');
    };

    const handleFormSubmit = async (e: React.FormEvent) => {
        e.preventDefault();

        // Manual validation for searchable select
        if (!selectedServiceId) {
            alert('Please select a service.');
            return;
        }
        if (selectedServiceId === 'custom' && !newSub.service_name.trim()) {
            alert('Please enter a custom service name.');
            return;
        }

        try {
            const selectedService = services.find(s => s.id === Number(selectedServiceId));
            const selectedPlan = plans.find(p => p.id === Number(selectedPlanId));
            const targetCountry = selectedPlan?.country || selectedService?.country || userCountry;

            if (isEditing && editSubId) {
                await api.put(`/subscriptions/${editSubId}`, { ...newSub, country: targetCountry });
            } else {
                const subData = {
                    ...newSub,
                    start_date: new Date().toISOString().split('T')[0],
                    country: targetCountry
                };
                await api.post('/subscriptions/', subData);
            }

            resetForm();
            fetchSubscriptions();

            // Auto-refresh recommendations after any change
            refreshRecommendations();

        } catch (error) {
            console.error('Failed to save subscription', error);
        }
    };

    const handleEditClick = (sub: Subscription) => {
        setIsEditing(true);
        setEditSubId(sub.id);

        // Find if it's a known service
        const service = services.find(s => s.name === sub.service_name);
        if (service) {
            setSelectedServiceId(service.id);
        } else {
            setSelectedServiceId('custom');
        }

        setNewSub({
            service_name: sub.service_name,
            cost: sub.cost,
            currency: sub.currency,
            billing_cycle: sub.billing_cycle,
            category: sub.category || 'OTT',
            start_date: sub.start_date,
            next_billing_date: sub.next_billing_date,
        });

        // Scroll to form (only needed on desktop or if we don't switch view)
        if (!isMobile) {
            window.scrollTo({ top: 0, behavior: 'smooth' });
        } else {
            setViewMode('add');
        }
    };

    const openDeleteModal = (sub: Subscription) => {
        setSubToDelete(sub);
        setIsModalOpen(true);
    };

    const closeDeleteModal = () => {
        setIsModalOpen(false);
        setSubToDelete(null);
    };

    const confirmDelete = async () => {
        if (!subToDelete) return;
        try {
            await api.delete(`/subscriptions/${subToDelete.id}`);
            fetchSubscriptions();
            closeDeleteModal();

            // If we were editing this sub, reset form
            if (editSubId === subToDelete.id) {
                resetForm();
            }

            // Auto-refresh recommendations after deleting a subscription
            refreshRecommendations();

        } catch (error) {
            console.error('Failed to delete subscription', error);
        }
    };

    const handleQuickRenew = async (sub: Subscription) => {
        try {
            const currentDate = new Date(sub.next_billing_date);
            const today = new Date();
            today.setHours(0, 0, 0, 0);

            let newDate = new Date(currentDate);

            // Advance by at least one cycle first (e.g. for "due soon" subscriptions that are already in the future)
            if (sub.billing_cycle === 'yearly') {
                newDate.setFullYear(newDate.getFullYear() + 1);
            } else {
                newDate.setMonth(newDate.getMonth() + 1);
            }
            
            // Loop to continue advancing the date until it is strictly in the future relative to today
            while (newDate <= today) {
                if (sub.billing_cycle === 'yearly') {
                    newDate.setFullYear(newDate.getFullYear() + 1);
                } else {
                    newDate.setMonth(newDate.getMonth() + 1);
                }
            }

            const formattedDate = newDate.toISOString().split('T')[0];

            await api.put(`/subscriptions/${sub.id}`, {
                service_name: sub.service_name,
                cost: sub.cost,
                currency: sub.currency,
                billing_cycle: sub.billing_cycle,
                category: sub.category || 'OTT',
                start_date: sub.start_date,
                next_billing_date: formattedDate,
                country: userCountry
            });

            fetchSubscriptions();
            refreshRecommendations();
        } catch (error) {
            console.error('Failed to quick renew subscription', error);
        }
    };

    const getSubscriptionStatus = (nextBillingDateStr: string) => {
        const diffDays = daysUntilBillingDate(nextBillingDateStr);

        if (diffDays < 0) return 'OVERDUE';
        if (diffDays <= 7) return 'DUE_SOON';
        return 'ACTIVE';
    };

    const filteredSubscriptions = subscriptions.filter(sub => {
        const matchesCategory = filterCategory === 'ALL' || (sub.category || 'OTT') === filterCategory;
        const status = getSubscriptionStatus(sub.next_billing_date);
        const matchesStatus = filterStatus === 'ALL' || status === filterStatus;
        return matchesCategory && matchesStatus;
    });

    const hasActiveFilters = filterCategory !== 'ALL' || filterStatus !== 'ALL';

    if (loading) return <SubscriptionsSkeleton />;

    return (
        <div className={styles.container}>
            <h1 className={styles.pageTitle}>My Subscriptions</h1>

            <div className={styles.content}>
                {/* Mobile Tabs */}
                {isMobile && (
                    <div className={styles.mobileTabs}>
                        <button
                            className={`${styles.tabButton} ${viewMode === 'list' ? styles.activeTab : ''}`}
                            onClick={() => setViewMode('list')}
                        >
                            My Subscriptions
                        </button>
                        <button
                            className={`${styles.tabButton} ${viewMode === 'add' ? styles.activeTab : ''}`}
                            onClick={() => setViewMode('add')}
                        >
                            {isEditing ? 'Edit Subscription' : 'Add New'}
                        </button>
                    </div>
                )}

                {(!isMobile || viewMode === 'list') && (
                    <div className={styles.leftColumn}>
                        {subscriptions.length === 0 ? (
                            <div className={styles.emptyStateContainer}>
                                <div className={styles.emptyIcon}>
                                    <DollarSign size={48} />
                                </div>
                                <h2 className={styles.emptyTitle}>No subscriptions yet</h2>
                                <p className={styles.emptySubtitle}>
                                    Start tracking your monthly recurring expenses by adding your first subscription service using the form.
                                </p>
                            </div>
                        ) : (
                            <>
                                {/* Unified Status & Category Filters */}
                                {/* Mobile Filter Dropdowns */}
                                <div className={styles.mobileFilterDropdowns}>
                                    <CustomSubFilterDropdown
                                        label="Status"
                                        value={filterStatus}
                                        onChange={(val) => setFilterStatus(val)}
                                        options={[
                                            { value: 'ALL', label: 'All', dotClass: styles.dotBlue },
                                            { value: 'OVERDUE', label: 'Renewal Due', dotClass: styles.dotRed, triggerClass: styles.triggerOverdue },
                                            { value: 'DUE_SOON', label: 'Due Soon', dotClass: styles.dotYellow, triggerClass: styles.triggerDueSoon },
                                            { value: 'ACTIVE', label: 'Active', dotClass: styles.dotGreen, triggerClass: styles.triggerActive },
                                        ]}
                                    />
                                    <CustomSubFilterDropdown
                                        label="Category"
                                        value={filterCategory}
                                        onChange={(val) => setFilterCategory(val)}
                                        options={[
                                            { value: 'ALL', label: 'All' },
                                            { value: 'OTT', label: 'Streaming' },
                                            { value: 'OTHER', label: 'Others' },
                                        ]}
                                    />
                                </div>

                                {/* Desktop Filter Rows */}
                                <div className={`${styles.filtersWrapper} ${styles.filtersWrapperDesktop}`}>
                                    <div className={styles.filterRow}>
                                        <span className={styles.filterLabel}>Status:</span>
                                        <div className={styles.filterContainer}>
                                            <button
                                                className={`${styles.filterPill} ${filterStatus === 'ALL' ? styles.activePill : ''}`}
                                                onClick={() => setFilterStatus('ALL')}
                                            >
                                                All
                                            </button>
                                            <button
                                                className={`${styles.filterPill} ${filterStatus === 'OVERDUE' ? styles.activeOverduePill : ''}`}
                                                onClick={() => setFilterStatus('OVERDUE')}
                                            >
                                                Renewal Due
                                            </button>
                                            <button
                                                className={`${styles.filterPill} ${filterStatus === 'DUE_SOON' ? styles.activeDueSoonPill : ''}`}
                                                onClick={() => setFilterStatus('DUE_SOON')}
                                            >
                                                Due Soon
                                            </button>
                                            <button
                                                className={`${styles.filterPill} ${filterStatus === 'ACTIVE' ? styles.activeActivePill : ''}`}
                                                onClick={() => setFilterStatus('ACTIVE')}
                                            >
                                                Active
                                            </button>
                                        </div>
                                    </div>

                                    <div className={styles.filterRow}>
                                        <span className={styles.filterLabel}>Category:</span>
                                        <div className={styles.filterContainer}>
                                            <button
                                                className={`${styles.filterPill} ${filterCategory === 'ALL' ? styles.activePill : ''}`}
                                                onClick={() => setFilterCategory('ALL')}
                                            >
                                                All
                                            </button>
                                            <button
                                                className={`${styles.filterPill} ${filterCategory === 'OTT' ? styles.activePill : ''}`}
                                                onClick={() => setFilterCategory('OTT')}
                                            >
                                                Streaming (OTT)
                                            </button>
                                            <button
                                                className={`${styles.filterPill} ${filterCategory === 'OTHER' ? styles.activePill : ''}`}
                                                onClick={() => setFilterCategory('OTHER')}
                                            >
                                                Others
                                            </button>
                                        </div>
                                    </div>
                                </div>

                                {filteredSubscriptions.length === 0 ? (
                                    <div className={styles.emptyStateContainer}>
                                        <div className={styles.emptyIcon}>
                                            <Filter size={48} />
                                        </div>
                                        <h2 className={styles.emptyTitle}>No matching subscriptions</h2>
                                        <p className={styles.emptySubtitle}>
                                            No subscriptions match your selected status or category filters. Try resetting the filters.
                                        </p>
                                        <button
                                            onClick={() => {
                                                setFilterStatus('ALL');
                                                setFilterCategory('ALL');
                                            }}
                                            className={styles.resetFiltersBtn}
                                        >
                                            Reset Filters
                                        </button>
                                    </div>
                                ) : (
                                    <div className={styles.categoriesContainer}>
                                        {[
                                            { id: 'OTT', title: 'Streaming (OTT)' },
                                            { id: 'OTHER', title: 'Other Subscriptions' }
                                        ]
                                            .filter(cat => filterCategory === 'ALL' || cat.id === filterCategory)
                                            .map(cat => {
                                                const catSubs = filteredSubscriptions.filter(s => (s.category || 'OTT') === cat.id);
                                                if (catSubs.length === 0) return null;

                                                return (
                                                    <section key={cat.id} className={styles.categorySection}>
                                                        <h2 className={styles.categoryTitle}>{cat.title}</h2>
                                                        <div className={styles.subGrid}>
                                                            {catSubs.map((sub) => {
                                                                const diffDays = daysUntilBillingDate(sub.next_billing_date);

                                                                let cardClass = styles.subCard;
                                                                let statusText = 'Active';
                                                                let statusClass = styles.badgeActive;
                                                                let dateClass = styles.detailValue;
                                                                let isOverdue = false;
                                                                let isDueSoon = false;

                                                                if (diffDays < 0) {
                                                                    cardClass = `${styles.subCard} ${styles.cardOverdue}`;
                                                                    statusText = 'Renewal Due';
                                                                    statusClass = styles.badgeOverdue;
                                                                    dateClass = `${styles.detailValue} ${styles.detailValueOverdue}`;
                                                                    isOverdue = true;
                                                                } else if (diffDays <= 7) {
                                                                    cardClass = `${styles.subCard} ${styles.cardDueSoon}`;
                                                                    statusText = 'Due Soon';
                                                                    statusClass = styles.badgeDueSoon;
                                                                    dateClass = `${styles.detailValue} ${styles.detailValueDueSoon}`;
                                                                    isDueSoon = true;
                                                                }

                                                                return (
                                                                    <div key={sub.id} className={cardClass}>
                                                                        <div className={styles.subHeader}>
                                                                            <div className={styles.serviceIdentity}>
                                                                                <ServiceIcon
                                                                                    name={sub.service_name}
                                                                                    logoUrl={sub.logo_url}
                                                                                    className={styles.serviceLogo}
                                                                                    fallbackClassName={styles.fallbackLogo}
                                                                                />
                                                                                <h3 className={styles.serviceName}>{sub.service_name}</h3>
                                                                            </div>
                                                                            <span className={statusClass}>{statusText}</span>
                                                                        </div>

                                                                        <div className={styles.subBody}>
                                                                            <div className={styles.costSection}>
                                                                                <p className={styles.costValue}>{formatCurrency(sub.cost, userCountry)}</p>
                                                                                <span className={styles.billingPeriod}>per {sub.billing_cycle === 'monthly' ? 'month' : 'year'}</span>
                                                                            </div>

                                                                            <div className={styles.billingDetail}>
                                                                                <div className={styles.detailItem}>
                                                                                    <span className={styles.detailLabel}>Next Bill</span>
                                                                                    <span className={dateClass}>{new Date(sub.next_billing_date).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })}</span>
                                                                                </div>
                                                                            </div>
                                                                        </div>

                                                                        <div className={styles.subFooter}>
                                                                            {(isOverdue || isDueSoon) && (
                                                                                <button onClick={() => handleQuickRenew(sub)} className={styles.renewBtn} title="Quickly roll billing date to next cycle">
                                                                                    <RefreshCw size={12} />
                                                                                    Renew
                                                                                </button>
                                                                            )}
                                                                            <button onClick={() => handleEditClick(sub)} className={styles.editBtn}>
                                                                                <Edit2 size={14} />
                                                                                Edit
                                                                            </button>
                                                                            <button onClick={() => openDeleteModal(sub)} className={styles.deleteBtn}>
                                                                                Cancel
                                                                            </button>
                                                                        </div>
                                                                    </div>
                                                                );
                                                            })}
                                                        </div>
                                                    </section>
                                                );
                                            })}
                                    </div>
                                )}
                            </>
                        )}
                    </div>
                )}

                {(!isMobile || viewMode === 'add') && (
                    <div className={styles.rightColumn}>
                        <section className={styles.addSection}>
                            <h2 className={styles.sectionTitle}>
                                {isEditing ? 'Edit Subscription' : 'Add New Subscription'}
                            </h2>
                            <form onSubmit={handleFormSubmit} className={styles.form}>
                                <div className={styles.field}>
                                    <label>Category</label>
                                    <CustomSelect
                                        value={newSub.category}
                                        onChange={(val) => {
                                            setNewSub({ ...newSub, category: val as string, service_name: '' });
                                            setSelectedServiceId('');
                                            setPlans([]);
                                        }}
                                        options={[
                                            { value: 'OTT', label: 'Streaming (OTT)' },
                                            { value: 'OTHER', label: 'Other Service' }
                                        ]}
                                        required
                                    />
                                </div>

                                <div className={styles.field}>
                                    <label>Service</label>
                                    <CustomSelect
                                        value={selectedServiceId}
                                        onChange={(val) => setSelectedServiceId(val === 'custom' ? 'custom' : Number(val))}
                                        options={services
                                            .filter(s => (s.category || 'OTT') === newSub.category)
                                            .map(service => ({
                                                value: service.id,
                                                text: service.name,
                                                label: (
                                                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.6rem' }}>
                                                        <ServiceIcon
                                                            name={service.name}
                                                            logoUrl={service.logo_url}
                                                            style={{ width: 20, height: 20, borderRadius: 5, objectFit: 'contain', fontSize: 11 }}
                                                        />
                                                        <span>{service.name}</span>
                                                    </span>
                                                )
                                            }))}
                                        placeholder="Search for a service..."
                                        disabled={isEditing}
                                        searchable
                                        onCustomAdd={(name) => {
                                            setSelectedServiceId('custom');
                                            setNewSub(prev => ({ ...prev, service_name: name }));
                                        }}
                                    />
                                </div>

                                {selectedServiceId === 'custom' && (
                                    <div className={styles.field}>
                                        <label>Custom Name</label>
                                        <input
                                            type="text"
                                            placeholder="Enter service name"
                                            value={newSub.service_name}
                                            onChange={(e) => setNewSub({ ...newSub, service_name: e.target.value })}
                                            required
                                            className={styles.input}
                                        />
                                    </div>
                                )}

                                {plans.length > 0 && selectedServiceId !== 'custom' && (
                                    <div className={styles.field}>
                                        <label style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                                            Plan
                                            <div className={styles.tooltipContainer}>
                                                <Info size={14} className={styles.tooltipIcon} />
                                                <div className={styles.tooltipPopover}>
                                                    <div className={styles.tooltipTitle}>Plan Pricing Accuracy</div>
                                                    <div className={styles.tooltipBody}>
                                                        Plan costs are estimated regional averages. You can freely review and edit the exact cost and billing date anytime below.
                                                    </div>
                                                </div>
                                            </div>
                                        </label>
                                        <CustomSelect
                                            value={selectedPlanId || ''}
                                            onChange={(val) => setSelectedPlanId(Number(val))}
                                            options={plans.map(plan => ({
                                                value: plan.id,
                                                label: `${plan.name} - ${formatCurrency(plan.cost, userCountry)}`
                                            }))}
                                            placeholder="Select a plan"
                                        />
                                    </div>
                                )}

                                <div className={styles.field}>
                                    <label>Cost</label>
                                    <div className={styles.iconInputWrapper}>
                                        <span className={styles.currencySymbol}>{getCurrencySymbol(userCountry)}</span>
                                        <input
                                            type="number"
                                            step="0.01"
                                            placeholder="0.00"
                                            value={newSub.cost || ''}
                                            onChange={(e) => setNewSub({ ...newSub, cost: parseFloat(e.target.value) || 0 })}
                                            required
                                            className={styles.inputWithIcon}
                                        />
                                    </div>
                                </div>

                                <div className={styles.field}>
                                    <label>Billing Cycle</label>
                                    <div className={styles.billingCycleToggleGroup}>
                                        <button
                                            type="button"
                                            className={`${styles.cycleToggleBtn} ${newSub.billing_cycle === 'monthly' ? styles.cycleToggleBtnActive : ''}`}
                                            onClick={() => setNewSub({ ...newSub, billing_cycle: 'monthly' })}
                                        >
                                            Monthly
                                        </button>
                                        <button
                                            type="button"
                                            className={`${styles.cycleToggleBtn} ${newSub.billing_cycle === 'yearly' ? styles.cycleToggleBtnActive : ''}`}
                                            onClick={() => setNewSub({ ...newSub, billing_cycle: 'yearly' })}
                                        >
                                            Yearly
                                        </button>
                                    </div>
                                </div>

                                <div className={styles.field}>
                                    <label>Next Billing Date</label>
                                    <div className={styles.datePickerWrapper}>
                                        <DatePicker
                                            selected={newSub.next_billing_date ? new Date(newSub.next_billing_date) : new Date()}
                                            onChange={(date: Date | null) => {
                                                if (date) {
                                                    const formatted = date.toISOString().split('T')[0];
                                                    setNewSub({ ...newSub, next_billing_date: formatted });
                                                }
                                            }}
                                            className={styles.inputWithIcon}
                                            dateFormat="MMM d, yyyy"
                                            minDate={new Date()}
                                            wrapperClassName={styles.fullWidth}
                                            popperClassName={styles.datePickerPopper}
                                            renderCustomHeader={(headerProps) => <CustomDatePickerHeader {...headerProps} />}
                                        />
                                        <div className={styles.inputIcon}>
                                            <Calendar size={18} />
                                        </div>
                                    </div>
                                </div>

                                <button type="submit" className={styles.button}>
                                    {isEditing ? <Edit2 size={18} className={styles.btnIcon} /> : <Plus size={18} className={styles.btnIcon} />}
                                    {isEditing ? 'Update Subscription' : 'Add Subscription'}
                                </button>

                                {isEditing && (
                                    <button type="button" onClick={resetForm} className={styles.secondaryButton}>
                                        Cancel Editing
                                    </button>
                                )}
                            </form>
                        </section>
                    </div>
                )}
            </div>

            {/* Custom Modal */}
            {isModalOpen && (
                <div className={styles.modalOverlay} onClick={closeDeleteModal}>
                    <div className={styles.modalContent} onClick={(e) => e.stopPropagation()}>
                        <h2 className={styles.modalTitle}>Cancel {subToDelete?.service_name}?</h2>
                        <p className={styles.modalText}>
                            Are you sure you want to remove your <strong>{subToDelete?.service_name}</strong> subscription? This action cannot be undone.
                        </p>
                        <div className={styles.modalActions}>
                            <button className={styles.cancelBtn} onClick={closeDeleteModal}>
                                Keep Subscription
                            </button>
                            <button className={styles.confirmDeleteBtn} onClick={confirmDelete}>
                                Yes, Cancel
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}
