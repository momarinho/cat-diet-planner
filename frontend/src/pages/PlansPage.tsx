import { Check, Lock, RotateCcw, Soup, UtensilsCrossed } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '../api/client';
import { DailyLogPanel } from '../components/DailyLogPanel';
import { TransitionPanel } from '../components/TransitionPanel';
import { useAppContext } from '../context/AppContext';
import type { DietPlan, DietPlanRevision, PlanPreviewResponse } from '../types/api';

function fmt(val: number, lang: string, digits = 1): string {
  return val.toLocaleString(lang === 'en' ? 'en-US' : 'pt-BR', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function describeItemDiffs(
  curr: DietPlanRevision,
  prev: DietPlanRevision | undefined,
  lang: string,
  dryLabel: string,
  wetLabel: string,
): string[] {
  if (!prev) return [];
  const lines: string[] = [];
  if (curr.meals_per_day !== prev.meals_per_day) {
    lines.push(`${prev.meals_per_day} → ${curr.meals_per_day}x`);
  }
  const prevDry = prev.items.find((i) => i.kcal_per_100g >= 200);
  const currDry = curr.items.find((i) => i.kcal_per_100g >= 200);
  if (prevDry && currDry && prevDry.grams_per_day !== currDry.grams_per_day) {
    lines.push(
      `${dryLabel}: ${fmt(prevDry.grams_per_day, lang)}g → ${fmt(currDry.grams_per_day, lang)}g`,
    );
  }
  const prevWet = prev.items.find((i) => i.kcal_per_100g < 200);
  const currWet = curr.items.find((i) => i.kcal_per_100g < 200);
  if (prevWet && currWet && prevWet.grams_per_day !== currWet.grams_per_day) {
    lines.push(
      `${wetLabel}: ${fmt(prevWet.grams_per_day, lang)}g → ${fmt(currWet.grams_per_day, lang)}g`,
    );
  }
  return lines;
}

export function PlansPage() {
  const { t, i18n } = useTranslation();
  const {
    activeCat,
    foods,
    draftPlan,
    setDraftPlan,
    selectedFoodForPlan,
    setSelectedFoodForPlan,
    showToast,
  } = useAppContext();

  const dryOptions = useMemo(
    () =>
      foods.filter(
        (f) => f.category === 'dry' || (f.category === 'therapeutic' && f.kcal_per_100g >= 200),
      ),
    [foods],
  );
  const wetOptions = useMemo(
    () =>
      foods.filter(
        (f) => f.category === 'wet' || (f.category === 'therapeutic' && f.kcal_per_100g < 200),
      ),
    [foods],
  );

  const [drySlug, setDrySlug] = useState('dry-adult-salmon-360');
  const [wetSlug, setWetSlug] = useState('wet-pouch-salmon-85');
  const [dryShare, setDryShare] = useState(65);
  const [mealsPerDay, setMealsPerDay] = useState(3);
  const [changeReason, setChangeReason] = useState('');
  const [plans, setPlans] = useState<DietPlan[]>([]);
  const [selectedPlanId, setSelectedPlanId] = useState<string | null>(null);
  const [preview, setPreview] = useState<PlanPreviewResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [bannerText, setBannerText] = useState<string | null>(null);
  const [usedAssistantDraft, setUsedAssistantDraft] = useState(false);
  const [subTab, setSubTab] = useState<'plan' | 'log' | 'transition'>('plan');

  const activePlan =
    plans.find((p) => p.id === selectedPlanId) ??
    plans.find((p) => p.is_active) ??
    plans[0] ??
    null;
  const currentRev = activePlan?.revisions[0] ?? null;

  const loadPlans = useCallback(async (catId: string) => {
    try {
      const res = await api.listCatPlans(catId);
      setPlans(res.items);
      setSelectedPlanId((prev) =>
        prev && res.items.some((p) => p.id === prev)
          ? prev
          : (res.items.find((p) => p.is_active)?.id ?? res.items[0]?.id ?? null),
      );
    } catch {
      setPlans([]);
      setSelectedPlanId(null);
    }
  }, []);

  useEffect(() => {
    if (!activeCat) {
      setPlans([]);
      setPreview(null);
      setSelectedPlanId(null);
      return;
    }
    setMealsPerDay(activeCat.preferred_meals_per_day);
    void loadPlans(activeCat.id);
  }, [activeCat, loadPlans]);

  useEffect(() => {
    if (draftPlan) {
      setDrySlug(draftPlan.dry_food_slug);
      setWetSlug(draftPlan.wet_food_slug);
      setDryShare(Math.round(draftPlan.dry_share_pct));
      setMealsPerDay(draftPlan.meals_per_day);
      setChangeReason('Rascunho aplicado do Assistente IA');
      setUsedAssistantDraft(true);
      setBannerText(
        t('plans.draftBanner', {
          dry: Math.round(draftPlan.dry_share_pct),
          wet: 100 - Math.round(draftPlan.dry_share_pct),
        }),
      );
      setDraftPlan(null);
    }
  }, [draftPlan, setDraftPlan, t]);

  useEffect(() => {
    if (selectedFoodForPlan) {
      if (selectedFoodForPlan.kcalPer100g >= 200) {
        setDrySlug(selectedFoodForPlan.slug);
      } else {
        setWetSlug(selectedFoodForPlan.slug);
      }
      setBannerText(t('plans.foodPickedBanner', { name: selectedFoodForPlan.slug }));
      setSelectedFoodForPlan(null);
    }
  }, [selectedFoodForPlan, setSelectedFoodForPlan, t]);

  useEffect(() => {
    if (!activeCat || dryOptions.length === 0 || wetOptions.length === 0) return;
    const validDry = dryOptions.some((f) => f.slug === drySlug) ? drySlug : dryOptions[0].slug;
    const validWet = wetOptions.some((f) => f.slug === wetSlug) ? wetSlug : wetOptions[0].slug;
    if (validDry !== drySlug) setDrySlug(validDry);
    if (validWet !== wetSlug) setWetSlug(validWet);

    const timer = window.setTimeout(() => {
      void api
        .previewPlan({
          cat_id: activeCat.id,
          dry_food_slug: validDry,
          wet_food_slug: validWet,
          dry_share_pct: dryShare,
          meals_per_day: mealsPerDay,
        })
        .then((res) => {
          setPreview(res);
          setError(null);
        })
        .catch((err) => {
          setError(err instanceof Error ? err.message : 'Preview error');
        });
    }, 150);

    return () => window.clearTimeout(timer);
  }, [activeCat, drySlug, wetSlug, dryShare, mealsPerDay, dryOptions, wetOptions]);

  const handleSave = async () => {
    if (!activeCat) return;
    setSaving(true);
    setError(null);
    try {
      const reason =
        changeReason.trim() || `Mix ${dryShare}/${100 - dryShare} (${mealsPerDay} refeições/dia)`;
      if (activePlan) {
        await api.addRevision(activePlan.id, {
          dry_food_slug: drySlug,
          wet_food_slug: wetSlug,
          dry_share_pct: dryShare,
          meals_per_day: mealsPerDay,
          change_reason: reason,
          actor_type: usedAssistantDraft ? 'assistant' : 'user',
        });
      } else {
        await api.createPlan(activeCat.id, {
          name: `Plano de ${activeCat.name}`,
          dry_food_slug: drySlug,
          wet_food_slug: wetSlug,
          dry_share_pct: dryShare,
          meals_per_day: mealsPerDay,
          change_reason: reason,
          actor_type: usedAssistantDraft ? 'assistant' : 'user',
          activate: true,
        });
      }
      setChangeReason('');
      setUsedAssistantDraft(false);
      setBannerText(null);
      await loadPlans(activeCat.id);
      showToast(t('plans.toastSaved'));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Save error');
    } finally {
      setSaving(false);
    }
  };

  const handleRollback = async (revisionId: string) => {
    if (!activeCat || !activePlan) return;
    setSaving(true);
    setError(null);
    try {
      await api.rollbackPlan(activePlan.id, revisionId);
      await loadPlans(activeCat.id);
      showToast(t('plans.toastRolledBack'));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Rollback error');
    } finally {
      setSaving(false);
    }
  };

  const handleActivatePlan = async (planId: string) => {
    if (!activeCat) return;
    setSaving(true);
    try {
      await api.activatePlan(planId);
      await loadPlans(activeCat.id);
      showToast(t('plans.planActivated'));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Activate error');
    } finally {
      setSaving(false);
    }
  };

  if (!activeCat) {
    return (
      <section className="flex flex-col gap-4">
        <h1 className="font-headline text-[22px] font-semibold text-on-surface">
          {t('nav.plans')}
        </h1>
        <p className="bg-surface border border-outline rounded-lg p-5 text-[14px] text-on-surface-variant shadow-card">
          {t('plans.needCat')}
        </p>
      </section>
    );
  }

  const dryItem = preview?.items.find((i) => i.food_slug === drySlug);
  const wetItem = preview?.items.find((i) => i.food_slug === wetSlug);
  const nextRev = (currentRev?.revision_number ?? 0) + 1;

  return (
    <section className="flex flex-col gap-4">
      <div className="flex items-center justify-between gap-2">
        <h1 className="font-headline text-[22px] font-semibold text-on-surface">
          {t('plans.title', { name: activeCat.name })}
        </h1>
        {currentRev && activePlan?.is_active && (
          <span className="px-2.5 py-0.5 rounded-full bg-safe-container text-on-safe-container text-[12px] font-bold tabular-nums shrink-0">
            {t('plans.activeBadge', { rev: currentRev.revision_number })}
          </span>
        )}
      </div>

      <div
        role="tablist"
        className="grid grid-cols-3 bg-surface border border-outline rounded-full p-1 gap-1"
      >
        {(
          [
            ['plan', 'plans.tabs.plan'],
            ['log', 'plans.tabs.log'],
            ['transition', 'plans.tabs.transition'],
          ] as const
        ).map(([key, labelKey]) => (
          <button
            key={key}
            role="tab"
            aria-selected={subTab === key}
            type="button"
            onClick={() => setSubTab(key)}
            className={`py-1.5 rounded-full text-[12px] font-bold transition-colors ${
              subTab === key ? 'bg-primary text-on-primary' : 'text-on-surface-variant'
            }`}
          >
            {t(labelKey)}
          </button>
        ))}
      </div>

      {subTab === 'log' && (
        <DailyLogPanel
          catId={activeCat.id}
          foods={foods}
          currentRevision={currentRev}
        />
      )}

      {subTab === 'transition' && (
        <TransitionPanel
          foods={foods}
          defaultKcal={currentRev?.target_kcal_per_day ?? preview?.target_kcal_per_day ?? 180}
          mealsPerDay={mealsPerDay}
        />
      )}

      {subTab === 'plan' && (
        <>
          {plans.length > 1 && (
        <div className="flex items-center gap-2 overflow-x-auto pb-0.5">
          {plans.map((p) => {
            const isSelected = activePlan?.id === p.id;
            return (
              <div key={p.id} className="inline-flex items-center gap-1 shrink-0">
                <button
                  type="button"
                  onClick={() => setSelectedPlanId(p.id)}
                  className={`inline-flex items-center gap-1 px-3 py-1 rounded-full text-[12px] font-bold border ${
                    isSelected
                      ? 'bg-primary text-on-primary border-primary'
                      : 'bg-surface text-on-surface border-outline'
                  }`}
                >
                  {p.is_active && <Check className="w-3.5 h-3.5" aria-hidden="true" />}
                  <span>{p.name}</span>
                </button>
                {!p.is_active && isSelected && (
                  <button
                    type="button"
                    disabled={saving}
                    onClick={() => void handleActivatePlan(p.id)}
                    className="px-2.5 py-1 rounded-full bg-safe-container text-on-safe-container text-[11px] font-bold"
                  >
                    {t('plans.activate')}
                  </button>
                )}
              </div>
            );
          })}
        </div>
      )}

      {bannerText && (
        <div className="rounded-md bg-secondary-container border border-outline px-3.5 py-2.5 text-[13px] text-on-secondary-container font-semibold">
          {bannerText}
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-md bg-critical-container border border-critical p-3 text-[13px] text-on-critical-container"
        >
          {error}
        </div>
      )}

      <article className="bg-secondary-container border border-outline rounded-lg p-5 shadow-card flex flex-col gap-3.5">
        <span className="inline-flex self-start items-center gap-1.5 px-3 py-1 rounded-full bg-surface text-on-secondary-container text-[12px] font-bold">
          <Lock className="w-3.5 h-3.5" aria-hidden="true" />
          <span>{t('plans.exactCodeBadge')}</span>
        </span>

        <div className="flex flex-col gap-1">
          <span className="font-display text-[30px] leading-tight font-semibold text-on-surface tabular-nums">
            {preview
              ? `${fmt(preview.target_kcal_per_day, i18n.language)} ${t('plans.perDay')}`
              : '—'}
          </span>
          {preview && (
            <span className="inline-flex self-start px-3 py-1 rounded-full bg-surface/80 font-mono text-[11px] text-on-secondary-container tabular-nums">
              RER {fmt(preview.rer_kcal, i18n.language)} x {preview.der_factor.toFixed(1)} ={' '}
              {fmt(preview.target_kcal_per_day, i18n.language)} (
              {preview.calculation_meta.basis_weight_kg} kg{' '}
              {preview.calculation_meta.basis_weight_source})
            </span>
          )}
        </div>

        <div className="flex flex-wrap gap-1.5 pt-1">
          <span className="px-2.5 py-1 rounded-full bg-surface text-on-surface text-[12px] font-semibold">
            {t(`lifeStages.${activeCat.life_stage}`)}
          </span>
          <span className="px-2.5 py-1 rounded-full bg-surface text-on-surface text-[12px] font-semibold">
            {activeCat.neutered ? t('common.neutered') : t('common.intact')}
          </span>
          {activeCat.bcs !== null && (
            <span className="px-2.5 py-1 rounded-full bg-buttercream text-on-buttercream text-[12px] font-bold tabular-nums">
              BCS {activeCat.bcs}/9
            </span>
          )}
          <select
            aria-label="Meals per day"
            value={mealsPerDay}
            onChange={(e) => setMealsPerDay(Number(e.target.value))}
            className="px-2.5 py-0.5 rounded-full bg-surface text-on-surface text-[12px] font-semibold border border-outline tabular-nums"
          >
            {[2, 3, 4, 5, 6].map((n) => (
              <option key={n} value={n}>
                {t('plans.mealsPill', { count: n })}
              </option>
            ))}
          </select>
        </div>

        {preview && preview.safety_warnings.length > 0 && (
          <div className="flex flex-col gap-1.5 pt-1">
            {preview.safety_warnings.map((code) => (
              <span
                key={code}
                title={code}
                className="px-3 py-1.5 rounded-md bg-caution-container text-on-caution-container text-[12px] font-semibold"
              >
                {t(`warnings.${code}`, { defaultValue: code })}
              </span>
            ))}
          </div>
        )}
      </article>

      <article className="bg-surface border border-outline rounded-lg p-5 shadow-card flex flex-col gap-4">
        <h2 className="font-headline text-[18px] font-semibold text-on-surface">
          {t('plans.bowlTitle')}
        </h2>

        <div className="grid grid-cols-1 gap-2">
          <label className="flex flex-col gap-1 text-[12px] font-bold text-on-surface-variant">
            {t('plans.dryLabel')}
            <select
              value={drySlug}
              onChange={(e) => setDrySlug(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-3 py-2 text-[14px] text-on-surface"
            >
              {dryOptions.map((food) => (
                <option key={food.slug} value={food.slug}>
                  {food.name} ({food.kcal_per_100g} kcal/100g)
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-[12px] font-bold text-on-surface-variant">
            {t('plans.wetLabel')}
            <select
              value={wetSlug}
              onChange={(e) => setWetSlug(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-3 py-2 text-[14px] text-on-surface"
            >
              {wetOptions.map((food) => (
                <option key={food.slug} value={food.slug}>
                  {food.name} ({food.kcal_per_100g} kcal/100g)
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="flex flex-col gap-2">
          <div className="flex items-center justify-between text-[12px] font-bold tabular-nums">
            <span className="text-on-primary-container">
              {dryShare}% {t('plans.dryShort')} (
              {dryItem ? fmt(dryItem.kcal_per_day, i18n.language) : '0'} kcal)
            </span>
            <span className="text-on-secondary-container">
              {100 - dryShare}% {t('plans.wetShort')} (
              {wetItem ? fmt(wetItem.kcal_per_day, i18n.language) : '0'} kcal)
            </span>
          </div>
          <div className="h-4 rounded-full bg-surface-variant overflow-hidden flex border border-outline">
            <div className="h-full bg-primary transition-all" style={{ width: `${dryShare}%` }} />
            <div
              className="h-full bg-secondary transition-all"
              style={{ width: `${100 - dryShare}%` }}
            />
          </div>
          <input
            type="range"
            min={0}
            max={100}
            step={5}
            aria-label="Dry vs wet share percentage"
            value={dryShare}
            onChange={(e) => setDryShare(Number(e.target.value))}
            className="w-full accent-[#E07A5F] cursor-pointer"
          />
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div className="bg-primary-container rounded-md p-3.5 flex flex-col gap-1">
            <div className="flex items-center gap-1.5 text-on-primary-container">
              <UtensilsCrossed className="w-4 h-4" aria-hidden="true" />
              <span className="text-[12px] font-bold">{t('plans.dryShort')}</span>
            </div>
            <span className="font-headline text-[18px] font-semibold tabular-nums">
              {t('plans.gramsDay', { value: fmt(dryItem?.grams_per_day ?? 0, i18n.language) })}
            </span>
            <span className="text-[13px] text-on-primary-container tabular-nums">
              {t('plans.perMeal', { value: fmt(dryItem?.grams_per_meal ?? 0, i18n.language) })}
            </span>
          </div>
          <div className="bg-secondary-container rounded-md p-3.5 flex flex-col gap-1">
            <div className="flex items-center gap-1.5 text-on-secondary-container">
              <Soup className="w-4 h-4" aria-hidden="true" />
              <span className="text-[12px] font-bold">{t('plans.wetShort')}</span>
            </div>
            <span className="font-headline text-[18px] font-semibold tabular-nums">
              {t('plans.gramsDay', { value: fmt(wetItem?.grams_per_day ?? 0, i18n.language) })}
            </span>
            <span className="text-[13px] text-on-secondary-container tabular-nums">
              {t('plans.perMeal', { value: fmt(wetItem?.grams_per_meal ?? 0, i18n.language) })}
            </span>
          </div>
        </div>

        <input
          type="text"
          value={changeReason}
          onChange={(e) => setChangeReason(e.target.value)}
          placeholder={t('plans.reasonPlaceholder')}
          className="w-full px-3.5 py-2 rounded border border-outline-variant text-[14px] focus:outline-none focus:border-primary"
        />

        <button
          type="button"
          disabled={saving || !preview}
          onClick={() => void handleSave()}
          className="w-full py-3 rounded-full bg-primary text-on-primary font-bold text-[14px] disabled:opacity-60"
        >
          {saving
            ? t('common.loading')
            : activePlan
              ? t('plans.saveRevision', { next: nextRev })
              : t('plans.saveNewPlan')}
        </button>
      </article>

      {activePlan && (
        <article className="bg-surface border border-outline rounded-lg p-5 shadow-card flex flex-col gap-3.5">
          <h2 className="font-headline text-[16px] font-semibold text-on-surface">
            {t('plans.historyTitle')}
          </h2>

          <div className="flex flex-col gap-3">
            {activePlan.revisions.map((rev, idx) => {
              const prevRev = activePlan.revisions[idx + 1];
              const isCurrent = rev.id === activePlan.current_revision_id;
              const dryPct = rev.items.find((i) => i.kcal_per_100g >= 200)?.share_kcal_pct ?? 0;
              const wetPct = 100 - dryPct;
              const diffLines = describeItemDiffs(
                rev,
                prevRev,
                i18n.language,
                t('plans.dryShort'),
                t('plans.wetShort'),
              );
              const dotClass = isCurrent
                ? 'bg-safe'
                : rev.actor_type === 'rollback'
                  ? 'bg-secondary'
                  : 'bg-primary';
              return (
                <div
                  key={rev.id}
                  className={`flex items-start gap-3 ${idx < activePlan.revisions.length - 1 ? 'pb-3 border-b border-outline' : ''}`}
                >
                  <span className={`w-3 h-3 rounded-full shrink-0 mt-1.5 ${dotClass}`} />
                  <div className="flex-1 flex flex-col gap-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-headline text-[15px] font-semibold tabular-nums">
                        v{rev.revision_number} {isCurrent ? t('plans.current') : ''}
                      </span>
                      <span className="px-2 py-0.5 rounded-full bg-surface-variant text-on-surface-variant text-[11px] font-bold">
                        {t(`plans.actor.${rev.actor_type}`)}
                      </span>
                    </div>
                    <p className="text-[12px] text-on-surface-variant truncate">{rev.change_reason}</p>
                    {rev.diff_from_previous && (
                      <div className="flex flex-wrap gap-1 tabular-nums">
                        {rev.diff_from_previous.kcal_delta !== 0 && (
                          <span className="px-2 py-0.5 rounded-full bg-buttercream text-on-buttercream text-[11px] font-bold">
                            {rev.diff_from_previous.kcal_delta > 0 ? '+' : ''}
                            {fmt(rev.diff_from_previous.kcal_delta, i18n.language)} kcal
                          </span>
                        )}
                        {rev.diff_from_previous.food_slugs_changed && (
                          <span className="px-2 py-0.5 rounded-full bg-lavender-milk text-on-lavender-milk text-[11px] font-bold">
                            {t('plans.diffFoods')}
                          </span>
                        )}
                        {diffLines.map((line) => (
                          <span
                            key={line}
                            className="px-2 py-0.5 rounded-full bg-surface-variant text-on-surface text-[11px] font-mono"
                          >
                            {line}
                          </span>
                        ))}
                      </div>
                    )}
                    <div className="flex items-center justify-between gap-2 flex-wrap pt-0.5">
                      <span className="text-[13px] text-on-surface-variant tabular-nums">
                        {fmt(rev.target_kcal_per_day, i18n.language)} kcal ({Math.round(dryPct)}/
                        {Math.round(wetPct)})
                      </span>
                      {!isCurrent && (
                        <button
                          type="button"
                          disabled={saving}
                          onClick={() => void handleRollback(rev.id)}
                          className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-surface-variant text-on-surface text-[12px] font-bold hover:bg-primary-container"
                        >
                          <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
                          <span>{t('plans.restore')}</span>
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          <p className="text-[12px] text-on-surface-variant pt-2 border-t border-outline">
            {t('plans.rollbackNote')}
          </p>
        </article>
      )}
        </>
      )}
    </section>
  );
}
