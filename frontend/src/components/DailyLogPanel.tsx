import { Plus, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '../api/client';
import { useAppContext } from '../context/AppContext';
import type {
  AppetiteNote,
  DietPlanRevision,
  FeedingLogListResponse,
  FoodItem,
} from '../types/api';

function todayIso(): string {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export function DailyLogPanel({
  catId,
  foods,
  currentRevision,
}: {
  catId: string;
  foods: FoodItem[];
  currentRevision: DietPlanRevision | null;
}) {
  const { t, i18n } = useTranslation();
  const { showToast } = useAppContext();

  const [selectedDate, setSelectedDate] = useState(todayIso());
  const [data, setData] = useState<FeedingLogListResponse | null>(null);
  const [mealNumber, setMealNumber] = useState(1);
  const [foodSlug, setFoodSlug] = useState(
    currentRevision?.items[0]?.food_slug ?? foods[0]?.slug ?? 'dry-adult-salmon-360',
  );
  const [servedGrams, setServedGrams] = useState(
    currentRevision?.items[0] ? String(currentRevision.items[0].grams_per_meal) : '20',
  );
  const [leftoverGrams, setLeftoverGrams] = useState('0');
  const [appetiteNote, setAppetiteNote] = useState<AppetiteNote>('normal');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadLogs = useCallback(async () => {
    try {
      const res = await api.listFeedingLogs(catId, selectedDate);
      setData(res);
      setMealNumber(Math.min(6, res.total + 1));
    } catch {
      setData(null);
    }
  }, [catId, selectedDate]);

  useEffect(() => {
    void loadLogs();
  }, [loadLogs]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await api.createFeedingLog(catId, {
        log_date: selectedDate,
        meal_number: mealNumber,
        food_slug: foodSlug,
        served_grams: Number(servedGrams.replace(',', '.')),
        leftover_grams: Number(leftoverGrams.replace(',', '.')) || 0,
        plan_revision_id: currentRevision?.id ?? null,
        appetite_note: appetiteNote,
      });
      setLeftoverGrams('0');
      await loadLogs();
      showToast(t('plans.log.savedToast'));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Log error');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (logId: string) => {
    try {
      await api.deleteFeedingLog(catId, logId);
      await loadLogs();
      showToast(t('plans.log.deletedToast'), 'info');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete error');
    }
  };

  const summary = data?.daily_summary;
  const targetKcal = currentRevision?.target_kcal_per_day ?? null;

  return (
    <div className="flex flex-col gap-4">
      <article className="bg-surface border border-outline rounded-lg p-4 shadow-card flex flex-col gap-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-headline text-[17px] font-semibold text-on-surface">
            {t('plans.log.title')}
          </h2>
          <input
            type="date"
            value={selectedDate}
            onChange={(e) => setSelectedDate(e.target.value)}
            className="px-2.5 py-1 rounded-full bg-surface-variant border border-outline text-[12px] font-semibold text-on-surface tabular-nums"
          />
        </div>

        <div className="grid grid-cols-3 gap-2 text-center tabular-nums">
          <div className="rounded-md bg-safe-container p-2.5">
            <strong className="block font-headline text-[18px] text-on-safe-container">
              {Math.round(summary?.adherence_pct ?? 0)}%
            </strong>
            <span className="text-[11px] font-semibold text-on-safe-container">
              {t('plans.log.adherence')}
            </span>
          </div>
          <div className="rounded-md bg-surface-variant p-2.5">
            <strong className="block font-headline text-[18px] text-on-surface">
              {summary?.total_consumed_grams ?? 0}g
            </strong>
            <span className="text-[11px] font-semibold text-on-surface-variant">
              {t('plans.log.consumed')}
            </span>
          </div>
          <div className="rounded-md bg-primary-container p-2.5">
            <strong className="block font-headline text-[18px] text-on-primary-container">
              {Math.round(summary?.total_kcal_consumed ?? 0)}
              {targetKcal ? `/${Math.round(targetKcal)}` : ''}
            </strong>
            <span className="text-[11px] font-semibold text-on-primary-container">kcal</span>
          </div>
        </div>

        {data && (
          <div className="flex flex-col gap-1.5 pt-1">
            <span className="text-[12px] font-bold text-on-surface-variant">
              {t('plans.log.weekTitle')}
            </span>
            <div className="grid grid-cols-7 gap-1.5 items-end h-16">
              {data.weekly_adherence.map((pt) => {
                const height = pt.meals_logged > 0 ? Math.max(12, Math.round(pt.adherence_pct)) : 8;
                const barColor = pt.has_refusal
                  ? 'bg-critical'
                  : pt.meals_logged === 0
                    ? 'bg-outline'
                    : pt.adherence_pct >= 80
                      ? 'bg-safe'
                      : 'bg-caution';
                return (
                  <div key={pt.log_date} className="flex flex-col items-center gap-1 h-full justify-end">
                    <div
                      title={`${pt.log_date}: ${Math.round(pt.adherence_pct)}% (${Math.round(pt.consumed_kcal)} kcal)`}
                      className={`w-full rounded-t ${barColor}`}
                      style={{ height: `${height}%` }}
                    />
                    <span className="text-[10px] font-mono text-on-surface-variant">
                      {pt.log_date.slice(8)}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </article>

      <form
        onSubmit={handleSubmit}
        className="bg-surface border border-outline rounded-lg p-4 shadow-card flex flex-col gap-3"
      >
        <div className="flex items-center gap-2">
          <Plus className="w-4 h-4 text-primary" aria-hidden="true" />
          <h3 className="font-headline text-[15px] font-semibold text-on-surface">
            {t('plans.log.addMeal')}
          </h3>
        </div>

        {error && (
          <div role="alert" className="rounded bg-critical-container border border-critical p-2.5 text-[12px] text-on-critical-container">
            {error}
          </div>
        )}

        <div className="grid grid-cols-3 gap-2">
          <label className="flex flex-col gap-1 text-[11px] font-bold text-on-surface-variant">
            {t('plans.log.mealNumber')}
            <select
              value={mealNumber}
              onChange={(e) => setMealNumber(Number(e.target.value))}
              className="rounded border border-outline-variant bg-surface px-2 py-2 text-[13px] text-on-surface"
            >
              {[1, 2, 3, 4, 5, 6].map((n) => (
                <option key={n} value={n}>
                  #{n}
                </option>
              ))}
            </select>
          </label>
          <label className="col-span-2 flex flex-col gap-1 text-[11px] font-bold text-on-surface-variant">
            {t('plans.log.food')}
            <select
              value={foodSlug}
              onChange={(e) => {
                const next = e.target.value;
                setFoodSlug(next);
                const revItem = currentRevision?.items.find((i) => i.food_slug === next);
                if (revItem) setServedGrams(String(revItem.grams_per_meal));
              }}
              className="rounded border border-outline-variant bg-surface px-2 py-2 text-[13px] text-on-surface"
            >
              {foods.map((food) => (
                <option key={food.slug} value={food.slug}>
                  {food.name}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="grid grid-cols-3 gap-2">
          <label className="flex flex-col gap-1 text-[11px] font-bold text-on-surface-variant">
            {t('plans.log.servedGrams')}
            <input
              type="number"
              step="0.1"
              min="0.1"
              required
              value={servedGrams}
              onChange={(e) => setServedGrams(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-2.5 py-2 text-[13px] text-on-surface tabular-nums"
            />
          </label>
          <label className="flex flex-col gap-1 text-[11px] font-bold text-on-surface-variant">
            {t('plans.log.leftoverGrams')}
            <input
              type="number"
              step="0.1"
              min="0"
              value={leftoverGrams}
              onChange={(e) => setLeftoverGrams(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-2.5 py-2 text-[13px] text-on-surface tabular-nums"
            />
          </label>
          <label className="flex flex-col gap-1 text-[11px] font-bold text-on-surface-variant">
            {t('plans.log.appetite')}
            <select
              value={appetiteNote}
              onChange={(e) => setAppetiteNote(e.target.value as AppetiteNote)}
              className="rounded border border-outline-variant bg-surface px-2 py-2 text-[13px] text-on-surface"
            >
              {(['enthusiastic', 'normal', 'reduced', 'refused'] as const).map((opt) => (
                <option key={opt} value={opt}>
                  {t(`plans.log.appetiteOptions.${opt}`)}
                </option>
              ))}
            </select>
          </label>
        </div>

        <button
          type="submit"
          disabled={saving}
          className="w-full py-2.5 rounded-full bg-primary text-on-primary font-bold text-[13px] disabled:opacity-60"
        >
          {saving ? t('common.loading') : t('plans.log.saveMeal')}
        </button>
      </form>

      <article className="bg-surface border border-outline rounded-lg p-4 shadow-card flex flex-col gap-2.5">
        {!data || data.items.length === 0 ? (
          <p className="text-[13px] text-on-surface-variant">{t('plans.log.empty')}</p>
        ) : (
          data.items.map((item) => (
            <div
              key={item.id}
              className="flex items-center justify-between gap-2 pb-2.5 border-b border-outline last:border-b-0 last:pb-0"
            >
              <div className="flex flex-col min-w-0">
                <span className="text-[13px] font-bold text-on-surface truncate">
                  #{item.meal_number} • {item.food_name}
                </span>
                <span className="text-[12px] text-on-surface-variant tabular-nums">
                  {item.consumed_grams.toLocaleString(i18n.language === 'en' ? 'en-US' : 'pt-BR')}g /{' '}
                  {item.served_grams}g ({Math.round(item.consumed_pct)}%)
                  {item.kcal_consumed !== null ? ` • ${item.kcal_consumed} kcal` : ''}
                  {item.appetite_note
                    ? ` • ${t(`plans.log.appetiteOptions.${item.appetite_note}`)}`
                    : ''}
                </span>
              </div>
              <button
                type="button"
                aria-label={t('common.delete')}
                onClick={() => void handleDelete(item.id)}
                className="p-1.5 rounded-full text-on-surface-variant hover:bg-critical-container hover:text-critical shrink-0"
              >
                <Trash2 className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>
          ))
        )}
      </article>
    </div>
  );
}
