import { Heart, Plus, Search, Soup, UtensilsCrossed } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';

import { api } from '../api/client';
import { CustomFoodModal } from '../components/foods/CustomFoodModal';
import { FoodDetailModal } from '../components/foods/FoodDetailModal';
import {
  getToxicitySeverityStyle,
  ToxicityCheckerCard,
} from '../components/foods/ToxicityCheckerCard';
import { useAppContext } from '../context/AppContext';
import type { FoodItem, ToxicIngredientItem } from '../types/api';

export function FoodsPage() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const { setSelectedFoodForPlan, refreshFoods, showToast } = useAppContext();
  const locale = i18n.language === 'en' ? 'en' : 'pt-BR';

  const [tab, setTab] = useState<'foods' | 'toxics'>('foods');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<'all' | 'dry' | 'wet' | 'therapeutic' | 'complete'>('all');
  const [foods, setFoods] = useState<FoodItem[]>([]);
  const [toxics, setToxics] = useState<ToxicIngredientItem[]>([]);
  const [detailFood, setDetailFood] = useState<FoodItem | null>(null);
  const [showCustomModal, setShowCustomModal] = useState(false);

  const loadFoods = useCallback(() => {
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
    loadFoods();
  }, [loadFoods]);

  useEffect(() => {
    void api
      .listToxicIngredients(tab === 'toxics' && search.trim() ? search.trim() : undefined)
      .then((res) => setToxics(res.items))
      .catch(() => setToxics([]));
  }, [tab, search]);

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
      <div className="flex items-center justify-between gap-2">
        <h1 className="font-headline text-[22px] font-semibold text-on-surface">
          {t('foods.title')}
        </h1>
        <button
          type="button"
          onClick={() => setShowCustomModal(true)}
          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-full bg-primary-container text-on-primary-container border border-outline text-[12px] font-bold shrink-0"
        >
          <Plus className="w-4 h-4" aria-hidden="true" />
          <span>{t('foods.custom.addButton')}</span>
        </button>
      </div>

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

      <ToxicityCheckerCard locale={locale} />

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
                      {food.is_custom
                        ? t('foods.custom.badge')
                        : t(`foods.categories.${food.category}`)}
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
            const style = getToxicitySeverityStyle(item.severity, t);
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

      {detailFood && (
        <FoodDetailModal
          food={detailFood}
          canUseInPlan={canUseInPlan(detailFood)}
          onClose={() => setDetailFood(null)}
          onUseInPlan={handleUseInPlan}
        />
      )}

      {showCustomModal && (
        <CustomFoodModal
          onClose={() => setShowCustomModal(false)}
          onCreated={async (created) => {
            setShowCustomModal(false);
            await refreshFoods();
            loadFoods();
            showToast(t('foods.custom.savedToast', { name: created.name }));
          }}
        />
      )}
    </section>
  );
}
