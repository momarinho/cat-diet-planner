import { X } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import type { FoodItem } from '../../types/api';

interface FoodDetailModalProps {
  food: FoodItem;
  canUseInPlan: boolean;
  onClose: () => void;
  onUseInPlan: (food: FoodItem) => void;
}

export function FoodDetailModal({
  food,
  canUseInPlan,
  onClose,
  onUseInPlan,
}: FoodDetailModalProps) {
  const { t } = useTranslation();

  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-end justify-center">
      <div className="w-full max-w-[430px] bg-surface rounded-t-lg p-5 max-h-[85vh] overflow-y-auto flex flex-col gap-3.5 border-t border-outline">
        <div className="flex items-start justify-between gap-2">
          <div className="flex flex-col">
            <h2 className="font-headline text-[18px] font-semibold text-on-surface">
              {food.name}
            </h2>
            <span className="text-[13px] text-on-surface-variant">
              {food.brand || t(`foods.categories.${food.category}`)} •{' '}
              {t(`foods.categories.${food.category}`)}
            </span>
          </div>
          <button type="button" onClick={onClose} aria-label={t('common.close')}>
            <X className="w-5 h-5 text-on-surface-variant" />
          </button>
        </div>

        {!food.is_complete_balanced && (
          <div className="rounded-md bg-buttercream text-on-buttercream p-3 text-[12px] font-semibold">
            {t('foods.details.treatNote')}
          </div>
        )}

        <div className="grid grid-cols-2 gap-2 text-[13px] tabular-nums">
          <div className="rounded bg-surface-variant p-2.5">
            <span className="block text-[11px] text-on-surface-variant">
              {t('foods.details.energy')}
            </span>
            <strong>{food.kcal_per_100g} kcal/100g</strong>
          </div>
          <div className="rounded bg-surface-variant p-2.5">
            <span className="block text-[11px] text-on-surface-variant">
              {t('foods.details.protein')}
            </span>
            <strong>{food.protein_pct ?? '—'}%</strong>
          </div>
          <div className="rounded bg-surface-variant p-2.5">
            <span className="block text-[11px] text-on-surface-variant">
              {t('foods.details.fat')}
            </span>
            <strong>{food.fat_pct ?? '—'}%</strong>
          </div>
          <div className="rounded bg-surface-variant p-2.5">
            <span className="block text-[11px] text-on-surface-variant">
              {t('foods.details.moisture')}
            </span>
            <strong>{food.moisture_pct ?? '—'}%</strong>
          </div>
          <div className="rounded bg-surface-variant p-2.5">
            <span className="block text-[11px] text-on-surface-variant">
              {t('foods.details.fiber')}
            </span>
            <strong>{food.fiber_pct ?? '—'}%</strong>
          </div>
          <div className="rounded bg-surface-variant p-2.5">
            <span className="block text-[11px] text-on-surface-variant">
              {t('foods.details.carbs')}
            </span>
            <strong>{food.carb_pct ?? '—'}%</strong>
          </div>
          <div className="rounded bg-secondary-container p-2.5">
            <span className="block text-[11px] text-on-secondary-container">
              {t('foods.details.phosphorus')}
            </span>
            <strong className="text-on-secondary-container">
              {food.phosphorus_pct ?? '—'}% ({food.phosphorus_g_per_1000kcal ?? '—'} g/1000 kcal)
            </strong>
          </div>
          <div className="rounded bg-surface-variant p-2.5">
            <span className="block text-[11px] text-on-surface-variant">
              {t('foods.details.sodium')}
            </span>
            <strong>
              {food.sodium_mg_per_100g !== null ? `${food.sodium_mg_per_100g} mg/100g` : '—'}
            </strong>
          </div>
        </div>

        {food.ingredients_raw && (
          <div className="flex flex-col gap-1">
            <span className="text-[12px] font-bold text-on-surface">
              {t('foods.details.ingredients')}
            </span>
            <p className="text-[13px] text-on-surface-variant leading-relaxed">
              {food.ingredients_raw}
            </p>
          </div>
        )}

        <p className="text-[12px] text-on-surface-variant pt-1 border-t border-outline">
          {t('foods.details.source')}: {food.source_name}
          {food.verified_at ? ` • ${food.verified_at}` : ''}
        </p>

        {canUseInPlan && (
          <button
            type="button"
            onClick={() => onUseInPlan(food)}
            className="w-full py-3 rounded-full bg-primary text-on-primary font-bold text-[14px]"
          >
            {t('foods.details.useInPlan')}
          </button>
        )}
      </div>
    </div>
  );
}
