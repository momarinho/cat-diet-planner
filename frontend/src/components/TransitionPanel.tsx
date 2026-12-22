import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '../api/client';
import type { FoodItem, TransitionScheduleResponse } from '../types/api';

export function TransitionPanel({
  foods,
  defaultKcal,
  mealsPerDay,
}: {
  foods: FoodItem[];
  defaultKcal: number;
  mealsPerDay: number;
}) {
  const { t, i18n } = useTranslation();
  const planFoods = foods.filter(
    (f) => f.category === 'dry' || f.category === 'wet' || f.category === 'therapeutic',
  );
  const [oldSlug, setOldSlug] = useState(planFoods[0]?.slug ?? 'dry-adult-salmon-360');
  const [newSlug, setNewSlug] = useState(
    planFoods[1]?.slug ?? planFoods[0]?.slug ?? 'dry-neutered-indoor-chicken',
  );
  const [days, setDays] = useState<7 | 10>(7);
  const [targetKcal, setTargetKcal] = useState(String(Math.round(defaultKcal)));
  const [schedule, setSchedule] = useState<TransitionScheduleResponse | null>(null);

  useEffect(() => {
    setTargetKcal(String(Math.round(defaultKcal)));
  }, [defaultKcal]);

  useEffect(() => {
    const kcal = Number(targetKcal);
    if (!oldSlug || !newSlug || !Number.isFinite(kcal) || kcal <= 0) return;
    const timer = window.setTimeout(() => {
      void api
        .getTransitionSchedule({
          target_kcal_per_day: kcal,
          old_food_slug: oldSlug,
          new_food_slug: newSlug,
          days,
          meals_per_day: mealsPerDay,
        })
        .then(setSchedule)
        .catch(() => setSchedule(null));
    }, 150);
    return () => window.clearTimeout(timer);
  }, [oldSlug, newSlug, days, targetKcal, mealsPerDay]);

  const lang = i18n.language === 'en' ? 'en-US' : 'pt-BR';

  return (
    <article className="bg-surface border border-outline rounded-lg p-4 shadow-card flex flex-col gap-3.5">
      <div className="flex flex-col gap-0.5">
        <h2 className="font-headline text-[17px] font-semibold text-on-surface">
          {t('plans.transition.title')}
        </h2>
        <p className="text-[12px] text-on-surface-variant">{t('plans.transition.subtitle')}</p>
      </div>

      <div className="grid grid-cols-1 gap-2">
        <label className="flex flex-col gap-1 text-[11px] font-bold text-on-surface-variant">
          {t('plans.transition.oldFood')}
          <select
            value={oldSlug}
            onChange={(e) => setOldSlug(e.target.value)}
            className="rounded border border-outline-variant bg-surface px-3 py-2 text-[13px] text-on-surface"
          >
            {planFoods.map((f) => (
              <option key={f.slug} value={f.slug}>
                {f.name} ({f.kcal_per_100g} kcal/100g)
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-[11px] font-bold text-on-surface-variant">
          {t('plans.transition.newFood')}
          <select
            value={newSlug}
            onChange={(e) => setNewSlug(e.target.value)}
            className="rounded border border-outline-variant bg-surface px-3 py-2 text-[13px] text-on-surface"
          >
            {planFoods.map((f) => (
              <option key={f.slug} value={f.slug}>
                {f.name} ({f.kcal_per_100g} kcal/100g)
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="grid grid-cols-2 gap-2 items-end">
        <label className="flex flex-col gap-1 text-[11px] font-bold text-on-surface-variant">
          {t('plans.transition.targetKcal')}
          <input
            type="number"
            min="20"
            max="1000"
            value={targetKcal}
            onChange={(e) => setTargetKcal(e.target.value)}
            className="rounded border border-outline-variant bg-surface px-3 py-1.5 text-[13px] text-on-surface tabular-nums"
          />
        </label>
        <div className="grid grid-cols-2 bg-surface-variant border border-outline rounded-full p-0.5 gap-0.5">
          {([7, 10] as const).map((d) => (
            <button
              key={d}
              type="button"
              onClick={() => setDays(d)}
              className={`py-1.5 rounded-full text-[12px] font-bold ${
                days === d ? 'bg-primary text-on-primary' : 'text-on-surface-variant'
              }`}
            >
              {t('plans.transition.daysOption', { count: d })}
            </button>
          ))}
        </div>
      </div>

      {schedule && (
        <div className="flex flex-col gap-2 pt-1">
          {schedule.schedule.map((row) => (
            <div key={row.day} className="rounded-md bg-surface-variant border border-outline p-2.5 flex flex-col gap-1.5">
              <div className="flex items-center justify-between text-[12px] font-bold tabular-nums">
                <span className="text-on-surface">
                  {t('plans.transition.dayLabel', { day: row.day })}
                </span>
                <span className="text-on-surface-variant">
                  {row.old_share_pct}% {t('plans.transition.oldShort')} / {row.new_share_pct}%{' '}
                  {t('plans.transition.newShort')}
                </span>
              </div>
              <div className="h-2.5 rounded-full bg-surface overflow-hidden flex border border-outline">
                <div className="h-full bg-outline-variant" style={{ width: `${row.old_share_pct}%` }} />
                <div className="h-full bg-secondary" style={{ width: `${row.new_share_pct}%` }} />
              </div>
              <div className="flex items-center justify-between text-[11px] font-mono tabular-nums text-on-surface-variant">
                <span>
                  {t('plans.transition.oldShort')}: {row.old_grams_per_day.toLocaleString(lang)}g (
                  {row.old_grams_per_meal.toLocaleString(lang)}g/{t('plans.transition.perMealShort')})
                </span>
                <span className="text-on-secondary-container font-bold">
                  {t('plans.transition.newShort')}: {row.new_grams_per_day.toLocaleString(lang)}g (
                  {row.new_grams_per_meal.toLocaleString(lang)}g/{t('plans.transition.perMealShort')})
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </article>
  );
}
