import { Heart, Search, ShieldCheck, Soup, UtensilsCrossed, X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';

import { api } from '../api/client';
import { useAppContext } from '../context/AppContext';
import type { FoodItem, ToxicityCheckResponse, ToxicIngredientItem } from '../types/api';

const QUICK_TESTS = ['cebola em pó', 'Alho', 'Uva', 'Lírio', 'Chocolate', 'Xilitol'];

export function FoodsPage() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const { setSelectedFoodForPlan, showToast } = useAppContext();
  const locale = i18n.language === 'en' ? 'en' : 'pt-BR';

  const [tab, setTab] = useState<'foods' | 'toxics'>('foods');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<'all' | 'dry' | 'wet' | 'therapeutic' | 'complete'>('all');
  const [foods, setFoods] = useState<FoodItem[]>([]);
  const [toxics, setToxics] = useState<ToxicIngredientItem[]>([]);
  const [checkQuery, setCheckQuery] = useState('cebola em pó');
  const [checkResult, setCheckResult] = useState<ToxicityCheckResponse | null>(null);
  const [detailFood, setDetailFood] = useState<FoodItem | null>(null);

  useEffect(() => {
    void api
      .listFoods({
        q: search.trim() || undefined,
        category: filter === 'dry' || filter === 'wet' || filter === 'therapeutic' ? filter : undefined,
        complete_only: filter === 'complete',
      })
      .then((res) => setFoods(res.items))
      .catch(() => setFoods([]));
  }, [search, filter]);

  useEffect(() => {
    void api
      .listToxicIngredients(tab === 'toxics' && search.trim() ? search.trim() : undefined)
      .then((res) => setToxics(res.items))
      .catch(() => setToxics([]));
  }, [tab, search]);

  useEffect(() => {
    const trimmed = checkQuery.trim();
    if (!trimmed) {
      setCheckResult(null);
      return;
    }
    const timer = window.setTimeout(() => {
      void api
        .checkToxicity(trimmed)
        .then(setCheckResult)
        .catch(() => setCheckResult(null));
    }, 180);
    return () => window.clearTimeout(timer);
  }, [checkQuery]);

  const severityBadge = (sev: string) => {
    if (sev === 'blocked_critical') {
      return {
        label: t('foods.blockedCritical'),
        box: 'bg-critical-container border-critical text-on-critical-container',
        pill: 'bg-critical text-white',
      };
    }
    if (sev === 'blocked_high') {
      return {
        label: t('foods.blockedHigh'),
        box: 'bg-critical-container border-critical text-on-critical-container',
        pill: 'bg-critical text-white',
      };
    }
    if (sev === 'caution') {
      return {
        label: t('foods.caution'),
        box: 'bg-caution-container border-caution text-on-caution-container',
        pill: 'bg-caution text-white',
      };
    }
    return {
      label: t('foods.notListed'),
      box: 'bg-surface border-outline text-on-surface',
      pill: 'bg-surface-variant text-on-surface-variant',
    };
  };

  const canUseInPlan = (food: FoodItem) =>
    food.category === 'dry' || food.category === 'wet' || food.category === 'therapeutic';

  const handleUseInPlan = (food: FoodItem) => {
    setSelectedFoodForPlan({
      slug: food.slug,
      category: food.category,
      kcalPer100g: food.kcal_per_100g,
    });
    setDetailFood(null);
    showToast(t('foods.details.sentToPlan', { name: food.name }));
    navigate('/plans');
  };

  return (
    <section className="flex flex-col gap-4">
      <h1 className="font-headline text-[22px] font-semibold text-on-surface">
        {t('foods.title')}
      </h1>

      <div
        role="tablist"
        className="grid grid-cols-2 bg-surface border border-outline rounded-full p-1 gap-1"
      >
        <button
          role="tab"
          aria-selected={tab === 'foods'}
          type="button"
          onClick={() => setTab('foods')}
          className={`py-2 rounded-full text-[12px] font-bold tabular-nums transition-colors ${
            tab === 'foods' ? 'bg-primary text-on-primary' : 'text-on-surface-variant'
          }`}
        >
          {t('foods.tabFoods', { count: foods.length })}
        </button>
        <button
          role="tab"
          aria-selected={tab === 'toxics'}
          type="button"
          onClick={() => setTab('toxics')}
          className={`py-2 rounded-full text-[12px] font-bold tabular-nums transition-colors ${
            tab === 'toxics' ? 'bg-primary text-on-primary' : 'text-on-surface-variant'
          }`}
        >
          {t('foods.tabToxics', { count: toxics.length })}
        </button>
      </div>

      <label className="relative flex items-center">
        <Search
          className="w-5 h-5 text-on-surface-variant absolute left-3.5 pointer-events-none"
          aria-hidden="true"
        />
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder={t('foods.searchPlaceholder')}
          className="w-full pl-10 pr-4 py-2.5 rounded-full bg-surface border border-outline text-on-surface text-[15px] shadow-card focus:outline-none focus:border-primary"
        />
      </label>

      <section className="bg-surface-variant border border-outline rounded-lg p-4 flex flex-col gap-3">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
            <ShieldCheck className="w-5 h-5" aria-hidden="true" />
          </div>
          <h2 className="font-headline text-[16px] font-semibold text-on-surface">
            {t('foods.checkerTitle')}
          </h2>
        </div>

        <input
          type="text"
          value={checkQuery}
          onChange={(e) => setCheckQuery(e.target.value)}
          placeholder={t('foods.checkerPlaceholder')}
          className="w-full px-3.5 py-2 rounded bg-surface border border-outline-variant text-[15px] text-on-surface focus:outline-none focus:border-primary"
        />

        {checkResult &&
          (() => {
            const style = severityBadge(checkResult.severity);
            const effect =
              checkResult.clinical_effects?.[locale] ?? checkResult.clinical_effects?.['pt-BR'];
            const action =
              checkResult.recommended_action?.[locale] ?? checkResult.recommended_action?.['pt-BR'];
            return (
              <div role="alert" className={`rounded border p-3.5 flex flex-col gap-2 ${style.box}`}>
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${style.pill}`}>
                    {style.label}
                  </span>
                  {checkResult.source_name && (
                    <span className="px-2 py-0.5 rounded-full bg-surface text-on-surface-variant text-[11px] font-semibold">
                      {checkResult.source_name}
                    </span>
                  )}
                </div>
                <span className="font-headline text-[16px] font-semibold">
                  {checkResult.matched_term
                    ? `${checkResult.matched_term} (${checkResult.canonical_name})`
                    : checkResult.query}
                </span>
                <p className="text-[13px]">{effect || t('foods.notListedNote')}</p>
                {action && <p className="text-[12px] font-bold">{action}</p>}
              </div>
            );
          })()}

        <div className="flex items-center gap-2 overflow-x-auto pb-0.5">
          {QUICK_TESTS.map((term) => (
            <button
              key={term}
              type="button"
              onClick={() => setCheckQuery(term)}
              className="px-3 py-1 rounded-full bg-surface border border-outline text-[12px] font-semibold text-on-surface shrink-0 hover:bg-primary-container"
            >
              {term}
            </button>
          ))}
        </div>
      </section>

      {tab === 'foods' ? (
        <>
          <div className="flex items-center gap-2 overflow-x-auto pb-1">
            {(
              [
                ['all', 'foods.filterAll'],
                ['dry', 'foods.filterDry'],
                ['wet', 'foods.filterWet'],
                ['therapeutic', 'foods.filterTherapeutic'],
                ['complete', 'foods.filterComplete'],
              ] as const
            ).map(([key, labelKey]) => (
              <button
                key={key}
                type="button"
                aria-pressed={filter === key}
                onClick={() => setFilter(key)}
                className={`px-3.5 py-1.5 rounded-full text-[12px] font-bold shrink-0 border transition-colors ${
                  filter === key
                    ? 'bg-primary text-on-primary border-primary'
                    : 'bg-surface text-on-surface border-outline'
                }`}
              >
                {t(labelKey)}
              </button>
            ))}
          </div>

          <div className="flex flex-col gap-3">
            {foods.map((food) => {
              const isLowPhos =
                food.phosphorus_g_per_1000kcal !== null && food.phosphorus_g_per_1000kcal <= 1.5;
              const Icon =
                food.category === 'wet'
                  ? Soup
                  : food.category === 'therapeutic'
                    ? Heart
                    : UtensilsCrossed;
              const iconBg =
                food.category === 'wet'
                  ? 'bg-secondary-container text-on-secondary-container'
                  : food.category === 'therapeutic'
                    ? 'bg-lavender-milk text-on-lavender-milk'
                    : 'bg-primary-container text-on-primary-container';
              return (
                <button
                  key={food.slug}
                  type="button"
                  onClick={() => setDetailFood(food)}
                  className="text-left bg-surface border border-outline rounded-md p-4 shadow-card flex flex-col gap-3 hover:border-primary/60 transition-colors"
                >
                  <div className="flex items-start justify-between gap-2 w-full">
                    <div className="flex items-center gap-3 min-w-0">
                      <div
                        className={`w-10 h-10 rounded-full flex items-center justify-center shrink-0 ${iconBg}`}
                      >
                        <Icon className="w-5 h-5" aria-hidden="true" />
                      </div>
                      <div className="flex flex-col min-w-0">
                        <h3 className="font-headline text-[16px] font-semibold text-on-surface truncate">
                          {food.name}
                        </h3>
                        <span className="text-[13px] text-on-surface-variant truncate">
                          {food.brand || t(`foods.categories.${food.category}`)}
                        </span>
                      </div>
                    </div>
                    <span className="px-2 py-0.5 rounded-full bg-surface-variant text-on-surface-variant text-[11px] font-semibold shrink-0">
                      {t(`foods.categories.${food.category}`)}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5 tabular-nums">
                    <span
                      className={`px-2.5 py-1 rounded-full text-[12px] font-bold ${
                        food.is_complete_balanced
                          ? 'bg-safe-container text-on-safe-container'
                          : 'bg-buttercream text-on-buttercream'
                      }`}
                    >
                      {food.is_complete_balanced
                        ? t('foods.completeBadge')
                        : t('foods.complementaryBadge')}
                    </span>
                    <span className="px-2.5 py-1 rounded-full bg-surface-variant text-on-surface text-[12px] font-semibold">
                      {food.kcal_per_100g} kcal/100g
                    </span>
                    {food.protein_pct !== null && (
                      <span className="px-2.5 py-1 rounded-full bg-surface-variant text-on-surface text-[12px] font-semibold">
                        {food.protein_pct}% prot.
                      </span>
                    )}
                    {food.phosphorus_g_per_1000kcal !== null && (
                      <span className="px-2.5 py-1 rounded-full bg-secondary-container text-on-secondary-container text-[12px] font-bold">
                        {isLowPhos
                          ? `${t('foods.lowPhosphorus')} (${food.phosphorus_g_per_1000kcal} g/1000 kcal)`
                          : `P: ${food.phosphorus_g_per_1000kcal} g/1000 kcal`}
                      </span>
                    )}
                  </div>
                </button>
              );
            })}
          </div>
        </>
      ) : (
        <div className="flex flex-col gap-3">
          {toxics.map((item) => {
            const style = severityBadge(item.severity);
            return (
              <article
                key={item.source_key}
                className={`rounded-md border p-4 flex flex-col gap-2 ${style.box}`}
              >
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${style.pill}`}>
                    {style.label}
                  </span>
                  <span className="text-[11px] font-semibold bg-surface text-on-surface-variant px-2 py-0.5 rounded-full">
                    {item.source_name}
                  </span>
                </div>
                <h3 className="font-headline text-[16px] font-semibold">{item.canonical_name}</h3>
                <p className="text-[13px]">
                  {item.clinical_effects[locale] ?? item.clinical_effects['pt-BR']}
                </p>
                <p className="text-[12px] font-semibold opacity-80">
                  {item.aliases.slice(0, 6).join(', ')}
                </p>
              </article>
            );
          })}
        </div>
      )}

      {/* Food Details Bottom Sheet */}
      {detailFood && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-end justify-center">
          <div className="w-full max-w-[430px] bg-surface rounded-t-lg p-5 max-h-[85vh] overflow-y-auto flex flex-col gap-3.5 border-t border-outline">
            <div className="flex items-start justify-between gap-2">
              <div className="flex flex-col">
                <h2 className="font-headline text-[18px] font-semibold text-on-surface">
                  {detailFood.name}
                </h2>
                <span className="text-[13px] text-on-surface-variant">
                  {detailFood.brand || t(`foods.categories.${detailFood.category}`)} •{' '}
                  {t(`foods.categories.${detailFood.category}`)}
                </span>
              </div>
              <button
                type="button"
                onClick={() => setDetailFood(null)}
                aria-label={t('common.close')}
              >
                <X className="w-5 h-5 text-on-surface-variant" />
              </button>
            </div>

            {!detailFood.is_complete_balanced && (
              <div className="rounded-md bg-buttercream text-on-buttercream p-3 text-[12px] font-semibold">
                {t('foods.details.treatNote')}
              </div>
            )}

            <div className="grid grid-cols-2 gap-2 text-[13px] tabular-nums">
              <div className="rounded bg-surface-variant p-2.5">
                <span className="block text-[11px] text-on-surface-variant">
                  {t('foods.details.energy')}
                </span>
                <strong>{detailFood.kcal_per_100g} kcal/100g</strong>
              </div>
              <div className="rounded bg-surface-variant p-2.5">
                <span className="block text-[11px] text-on-surface-variant">
                  {t('foods.details.protein')}
                </span>
                <strong>{detailFood.protein_pct ?? '—'}%</strong>
              </div>
              <div className="rounded bg-surface-variant p-2.5">
                <span className="block text-[11px] text-on-surface-variant">
                  {t('foods.details.fat')}
                </span>
                <strong>{detailFood.fat_pct ?? '—'}%</strong>
              </div>
              <div className="rounded bg-surface-variant p-2.5">
                <span className="block text-[11px] text-on-surface-variant">
                  {t('foods.details.moisture')}
                </span>
                <strong>{detailFood.moisture_pct ?? '—'}%</strong>
              </div>
              <div className="rounded bg-surface-variant p-2.5">
                <span className="block text-[11px] text-on-surface-variant">
                  {t('foods.details.fiber')}
                </span>
                <strong>{detailFood.fiber_pct ?? '—'}%</strong>
              </div>
              <div className="rounded bg-surface-variant p-2.5">
                <span className="block text-[11px] text-on-surface-variant">
                  {t('foods.details.carbs')}
                </span>
                <strong>{detailFood.carb_pct ?? '—'}%</strong>
              </div>
              <div className="rounded bg-secondary-container p-2.5">
                <span className="block text-[11px] text-on-secondary-container">
                  {t('foods.details.phosphorus')}
                </span>
                <strong className="text-on-secondary-container">
                  {detailFood.phosphorus_pct ?? '—'}% ({detailFood.phosphorus_g_per_1000kcal ?? '—'}{' '}
                  g/1000 kcal)
                </strong>
              </div>
              <div className="rounded bg-surface-variant p-2.5">
                <span className="block text-[11px] text-on-surface-variant">
                  {t('foods.details.sodium')}
                </span>
                <strong>
                  {detailFood.sodium_mg_per_100g !== null
                    ? `${detailFood.sodium_mg_per_100g} mg/100g`
                    : '—'}
                </strong>
              </div>
            </div>

            {detailFood.ingredients_raw && (
              <div className="flex flex-col gap-1">
                <span className="text-[12px] font-bold text-on-surface">
                  {t('foods.details.ingredients')}
                </span>
                <p className="text-[13px] text-on-surface-variant leading-relaxed">
                  {detailFood.ingredients_raw}
                </p>
              </div>
            )}

            <p className="text-[12px] text-on-surface-variant pt-1 border-t border-outline">
              {t('foods.details.source')}: {detailFood.source_name}
              {detailFood.verified_at ? ` • ${detailFood.verified_at}` : ''}
            </p>

            {canUseInPlan(detailFood) && (
              <button
                type="button"
                onClick={() => handleUseInPlan(detailFood)}
                className="w-full py-3 rounded-full bg-primary text-on-primary font-bold text-[14px]"
              >
                {t('foods.details.useInPlan')}
              </button>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
