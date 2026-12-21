import { Heart, Search, ShieldCheck, Soup, UtensilsCrossed } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '../api/client';
import type { FoodItem, ToxicityCheckResponse, ToxicIngredientItem } from '../types/api';

const QUICK_TESTS = ['cebola em pó', 'Alho', 'Uva', 'Lírio', 'Chocolate', 'Xilitol'];

export function FoodsPage() {
  const { t, i18n } = useTranslation();
  const locale = i18n.language === 'en' ? 'en' : 'pt-BR';

  const [tab, setTab] = useState<'foods' | 'toxics'>('foods');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<'all' | 'dry' | 'wet' | 'therapeutic' | 'complete'>('all');
  const [foods, setFoods] = useState<FoodItem[]>([]);
  const [toxics, setToxics] = useState<ToxicIngredientItem[]>([]);
  const [checkQuery, setCheckQuery] = useState('cebola em pó');
  const [checkResult, setCheckResult] = useState<ToxicityCheckResponse | null>(null);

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

  return (
    <section className="flex flex-col gap-4">
      <h1 className="font-headline text-[22px] font-semibold text-on-surface">
        {t('foods.title')}
      </h1>

      {/* Segmented pill toggle */}
      <div role="tablist" className="grid grid-cols-2 bg-surface border border-outline rounded-full p-1 gap-1">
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

      {/* Search bar */}
      <label className="relative flex items-center">
        <Search className="w-5 h-5 text-on-surface-variant absolute left-3.5 pointer-events-none" aria-hidden="true" />
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder={t('foods.searchPlaceholder')}
          className="w-full pl-10 pr-4 py-2.5 rounded-full bg-surface border border-outline text-on-surface text-[15px] shadow-card focus:outline-none focus:border-primary"
        />
      </label>

      {/* Featured Deterministic Toxicity Checker */}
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

        {checkResult && (() => {
          const style = severityBadge(checkResult.severity);
          const effect = checkResult.clinical_effects?.[locale] ?? checkResult.clinical_effects?.['pt-BR'];
          const action = checkResult.recommended_action?.[locale] ?? checkResult.recommended_action?.['pt-BR'];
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
                <article
                  key={food.slug}
                  className="bg-surface border border-outline rounded-md p-4 shadow-card flex flex-col gap-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-3 min-w-0">
                      <div className={`w-10 h-10 rounded-full flex items-center justify-center shrink-0 ${iconBg}`}>
                        <Icon className="w-5 h-5" aria-hidden="true" />
                      </div>
                      <div className="flex flex-col min-w-0">
                        <h3 className="font-headline text-[16px] font-semibold text-on-surface truncate">
                          {food.name}
                        </h3>
                        <span className="text-[13px] text-on-surface-variant truncate">
                          {food.brand || food.category}
                        </span>
                      </div>
                    </div>
                    <span className="px-2 py-0.5 rounded-full bg-surface-variant text-on-surface-variant text-[11px] font-semibold shrink-0">
                      {food.category}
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
                      {food.is_complete_balanced ? t('foods.completeBadge') : t('foods.complementaryBadge')}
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
                </article>
              );
            })}
          </div>
        </>
      ) : (
        <div className="flex flex-col gap-3">
          {toxics.map((item) => {
            const style = severityBadge(item.severity);
            return (
              <article key={item.source_key} className={`rounded-md border p-4 flex flex-col gap-2 ${style.box}`}>
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${style.pill}`}>
                    {style.label}
                  </span>
                  <span className="text-[11px] font-semibold bg-surface text-on-surface-variant px-2 py-0.5 rounded-full">
                    {item.source_name}
                  </span>
                </div>
                <h3 className="font-headline text-[16px] font-semibold">{item.canonical_name}</h3>
                <p className="text-[13px]">{item.clinical_effects[locale] ?? item.clinical_effects['pt-BR']}</p>
                <p className="text-[12px] font-semibold opacity-80">
                  {item.aliases.slice(0, 6).join(', ')}
                </p>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
