import {
  Ban,
  Cat as CatIcon,
  Check,
  Droplets,
  FileText,
  HelpCircle,
  Lightbulb,
  Pencil,
  Plus,
  PlusCircle,
  Sparkles,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';

import { api } from '../api/client';
import { CatFormModal } from '../components/cats/CatFormModal';
import { AvatarPickerModal, BcsGuideModal } from '../components/cats/CatUtilityModals';
import { CheckinModal } from '../components/cats/CheckinModal';
import { formatWeight, WeightChart } from '../components/cats/WeightChart';
import { avatarForCat, useAppContext, type CatAvatarKey } from '../context/AppContext';
import type { WeightRecord } from '../types/api';

export function CatsPage() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const { cats, activeCat, setActiveCatId, refreshCats, loadingCats, apiError, showToast } =
    useAppContext();
  const [weights, setWeights] = useState<WeightRecord[]>([]);
  const [formMode, setFormMode] = useState<'create' | 'edit' | null>(null);
  const [showCheckinModal, setShowCheckinModal] = useState(false);
  const [showAvatarModal, setShowAvatarModal] = useState(false);
  const [showBcsGuide, setShowBcsGuide] = useState(false);
  const [demoError, setDemoError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const loadWeights = useCallback(async (catId: string) => {
    try {
      const res = await api.listWeights(catId);
      setWeights(res.items);
    } catch {
      setWeights([]);
    }
  }, []);

  useEffect(() => {
    if (activeCat) {
      void loadWeights(activeCat.id);
    } else {
      setWeights([]);
    }
  }, [activeCat, loadWeights]);

  const handleLoadDemo = async () => {
    setSaving(true);
    setDemoError(null);
    try {
      const milo = await api.createCat({
        name: 'Milo',
        avatar_key: 'orange_tabby',
        sex: 'male',
        breed: 'SRD',
        age_months: 48,
        weight_kg: 4.95,
        ideal_weight_kg: 4.2,
        bcs: 7,
        neutered: true,
        life_stage: 'adult',
        goal: 'loss',
        activity_level: 'sedentary',
        preferred_meals_per_day: 3,
        clinical_conditions: ['urinary'],
        restrictions: ['frango'],
      });
      const dayMs = 86_400_000;
      const now = Date.now();
      await api.createWeight(milo.id, {
        recorded_at: new Date(now - 30 * dayMs).toISOString(),
        weight_kg: 4.95,
        context: 'fasting',
        appetite: 'normal',
        energy: 'normal',
      });
      await api.createWeight(milo.id, {
        recorded_at: new Date(now - 14 * dayMs).toISOString(),
        weight_kg: 4.88,
        context: 'fasting',
        appetite: 'reduced',
        energy: 'normal',
      });
      await api.createWeight(milo.id, {
        recorded_at: new Date(now).toISOString(),
        weight_kg: 4.8,
        context: 'fasting',
        appetite: 'normal',
        energy: 'high',
      });
      await api.createPlan(milo.id, {
        name: 'Plano perda gradual',
        dry_food_slug: 'dry-adult-salmon-360',
        wet_food_slug: 'wet-pouch-salmon-85',
        dry_share_pct: 65,
        meals_per_day: 3,
        change_reason: 'Plano inicial 65/35',
        actor_type: 'user',
        activate: true,
      });

      const luna = await api.createCat({
        name: 'Luna',
        avatar_key: 'gray_tuxedo',
        sex: 'female',
        breed: 'SRD',
        age_months: 30,
        weight_kg: 3.7,
        ideal_weight_kg: 3.7,
        bcs: 5,
        neutered: true,
        life_stage: 'adult',
        goal: 'maintenance',
        activity_level: 'moderate',
        preferred_meals_per_day: 3,
        clinical_conditions: [],
        restrictions: [],
      });
      await api.createWeight(luna.id, {
        recorded_at: new Date(now - 10 * dayMs).toISOString(),
        weight_kg: 3.72,
        context: 'fasting',
        appetite: 'normal',
        energy: 'high',
      });
      await api.createWeight(luna.id, {
        recorded_at: new Date(now).toISOString(),
        weight_kg: 3.7,
        context: 'fasting',
        appetite: 'normal',
        energy: 'normal',
      });

      await refreshCats(milo.id);
      await loadWeights(milo.id);
      showToast(t('cats.demoLoaded'));
    } catch (err) {
      setDemoError(err instanceof Error ? err.message : 'Error');
    } finally {
      setSaving(false);
    }
  };

  const handleUpdateAvatar = async (nextKey: CatAvatarKey) => {
    if (!activeCat) return;
    setSaving(true);
    try {
      await api.updateCat(activeCat.id, { avatar_key: nextKey });
      await refreshCats(activeCat.id);
      setShowAvatarModal(false);
      showToast(t('cats.toastAvatar'));
    } finally {
      setSaving(false);
    }
  };

  const bcsValue = activeCat?.bcs ?? null;
  const bcsBadgeClass =
    bcsValue !== null && bcsValue >= 7
      ? 'bg-caution-container text-on-caution-container'
      : bcsValue !== null && bcsValue <= 3
        ? 'bg-critical-container text-on-critical-container'
        : 'bg-safe-container text-on-safe-container';

  const labelFor = (prefix: string, val: string) => t(`${prefix}.${val}`, { defaultValue: val });

  return (
    <section className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h1 className="font-headline text-[22px] font-semibold text-on-surface">
          {t('cats.title')}
        </h1>
        <button
          type="button"
          aria-label={t('cats.createFirst')}
          onClick={() => setFormMode('create')}
          className="w-9 h-9 rounded-full bg-primary-container text-on-primary-container border border-outline flex items-center justify-center shadow-card"
        >
          <Plus className="w-5 h-5" aria-hidden="true" />
        </button>
      </div>

      {apiError && (
        <div
          role="alert"
          className="rounded-md bg-critical-container border border-critical p-3 text-[13px] text-on-critical-container"
        >
          {t('common.apiOffline', { msg: apiError })}
        </div>
      )}

      {/* Horizontal cat avatar carousel */}
      <div className="flex items-center gap-4 overflow-x-auto pb-1">
        {cats.map((cat) => {
          const selected = cat.id === activeCat?.id;
          const img = avatarForCat(cat.name, cat.avatar_key);
          return (
            <button
              key={cat.id}
              type="button"
              onClick={() => setActiveCatId(cat.id)}
              className="flex flex-col items-center gap-1.5 shrink-0"
            >
              <div
                className={`relative p-1 rounded-full border-2 ${
                  selected
                    ? 'border-primary bg-primary-container'
                    : 'border-lavender-milk bg-lavender-milk'
                }`}
              >
                {img ? (
                  <img src={img} alt={cat.name} className="w-14 h-14 rounded-full object-cover" />
                ) : (
                  <div className="w-14 h-14 rounded-full bg-surface flex items-center justify-center text-on-surface-variant">
                    <CatIcon className="w-7 h-7" aria-hidden="true" />
                  </div>
                )}
                {selected && (
                  <span className="absolute -bottom-0.5 -right-0.5 w-5 h-5 rounded-full bg-primary text-on-primary flex items-center justify-center border-2 border-surface">
                    <Check className="w-3 h-3" aria-hidden="true" />
                  </span>
                )}
              </div>
              <span
                className={`text-[12px] font-bold ${selected ? 'text-on-surface' : 'text-on-surface-variant'}`}
              >
                {cat.name}
              </span>
            </button>
          );
        })}

        <button
          type="button"
          onClick={() => setFormMode('create')}
          className="flex flex-col items-center gap-1.5 shrink-0"
        >
          <div className="w-16 h-16 rounded-full border-2 border-dashed border-outline-variant bg-surface flex items-center justify-center text-on-surface-variant">
            <Plus className="w-5 h-5" aria-hidden="true" />
          </div>
          <span className="text-[12px] font-bold text-on-surface-variant">{t('cats.addNew')}</span>
        </button>
      </div>

      {!loadingCats && !activeCat && (
        <article className="bg-surface border border-outline rounded-lg p-6 shadow-card text-center flex flex-col items-center gap-3">
          <div className="w-14 h-14 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center">
            <CatIcon className="w-7 h-7" />
          </div>
          <h2 className="font-headline text-[18px] font-semibold">{t('cats.emptyTitle')}</h2>
          <p className="text-[14px] text-on-surface-variant">{t('cats.emptySubtitle')}</p>
          {demoError && (
            <p className="text-[13px] text-on-critical-container bg-critical-container rounded p-2 w-full">
              {demoError}
            </p>
          )}
          <div className="flex flex-col gap-2 w-full pt-1">
            <button
              type="button"
              onClick={() => setFormMode('create')}
              className="w-full px-5 py-2.5 rounded-full bg-primary text-on-primary font-bold text-[14px]"
            >
              {t('cats.createFirst')}
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={() => void handleLoadDemo()}
              className="w-full inline-flex items-center justify-center gap-1.5 px-5 py-2.5 rounded-full bg-secondary-container text-on-secondary-container font-bold text-[14px] disabled:opacity-60"
            >
              <Sparkles className="w-4 h-4" aria-hidden="true" />
              <span>{saving ? t('common.loading') : t('cats.loadDemo')}</span>
            </button>
          </div>
        </article>
      )}

      {activeCat && (
        <>
          <article className="bg-surface border border-outline rounded-lg p-5 shadow-card flex flex-col gap-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-3.5 min-w-0">
                <button
                  type="button"
                  aria-label={t('cats.changeAvatar')}
                  onClick={() => setShowAvatarModal(true)}
                  className="relative shrink-0 group"
                >
                  {avatarForCat(activeCat.name, activeCat.avatar_key) ? (
                    <img
                      src={avatarForCat(activeCat.name, activeCat.avatar_key)!}
                      alt={activeCat.name}
                      className="w-14 h-14 rounded-full object-cover border-2 border-primary-container"
                    />
                  ) : (
                    <div className="w-14 h-14 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center">
                      <CatIcon className="w-7 h-7" />
                    </div>
                  )}
                  <span className="absolute -bottom-0.5 -right-0.5 w-5 h-5 rounded-full bg-surface border border-outline text-on-surface-variant flex items-center justify-center shadow-sm group-hover:text-on-primary-container group-hover:bg-primary-container">
                    <Pencil className="w-3 h-3" aria-hidden="true" />
                  </span>
                </button>
                <div className="flex flex-col gap-0.5 min-w-0">
                  <h2 className="font-headline text-[18px] font-semibold text-on-surface truncate">
                    {activeCat.name}
                  </h2>
                  <p className="text-[13px] text-on-surface-variant">
                    {[
                      activeCat.breed || 'SRD',
                      t(`common.${activeCat.sex}`),
                      activeCat.neutered ? t('common.neutered') : t('common.intact'),
                      activeCat.age_months >= 24
                        ? t('common.years', { count: Math.floor(activeCat.age_months / 12) })
                        : t('common.months', { count: activeCat.age_months }),
                    ].join(' • ')}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-1.5 shrink-0">
                <button
                  type="button"
                  aria-label={t('report.openButton')}
                  title={t('report.openButton')}
                  onClick={() => navigate(`/cats/${activeCat.id}/report`)}
                  className="p-1.5 rounded-full bg-secondary-container text-on-secondary-container hover:opacity-85"
                >
                  <FileText className="w-4 h-4" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  aria-label={t('cats.editProfile')}
                  onClick={() => setFormMode('edit')}
                  className="px-3 py-1.5 rounded-full bg-surface-variant text-on-surface text-[12px] font-bold hover:bg-primary-container"
                >
                  {t('cats.editProfile')}
                </button>
              </div>
            </div>

            {(activeCat.clinical_conditions.length > 0 || activeCat.restrictions.length > 0) && (
              <div className="flex flex-wrap gap-2">
                {activeCat.clinical_conditions.map((cond) => (
                  <span
                    key={cond}
                    className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-buttercream text-on-buttercream text-[12px] font-bold"
                  >
                    <Droplets className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>{cond}</span>
                  </span>
                ))}
                {activeCat.restrictions.map((item) => (
                  <span
                    key={item}
                    className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-blush text-on-blush text-[12px] font-bold"
                  >
                    <Ban className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>{item}</span>
                  </span>
                ))}
              </div>
            )}

            <div className="grid grid-cols-3 gap-2.5">
              <div className="bg-surface-variant rounded p-3 flex flex-col items-center text-center gap-0.5">
                <span className="text-[12px] font-semibold text-on-surface-variant">
                  {t('cats.weight')}
                </span>
                <span className="font-headline text-[16px] font-semibold tabular-nums">
                  {formatWeight(activeCat.weight_kg, i18n.language)} kg
                </span>
              </div>
              <div className="bg-secondary-container rounded p-3 flex flex-col items-center text-center gap-0.5">
                <span className="text-[12px] font-semibold text-on-secondary-container">
                  {t('cats.ideal')}
                </span>
                <span className="font-headline text-[16px] font-semibold text-on-secondary-container tabular-nums">
                  {activeCat.ideal_weight_kg !== null
                    ? `${formatWeight(activeCat.ideal_weight_kg, i18n.language)} kg`
                    : '—'}
                </span>
              </div>
              <div className="bg-primary-container rounded p-3 flex flex-col items-center text-center gap-0.5">
                <span className="text-[12px] font-semibold text-on-primary-container">
                  {t('cats.goal')}
                </span>
                <span className="font-headline text-[15px] font-semibold text-on-primary-container">
                  {t(`goals.${activeCat.goal}`)}
                </span>
              </div>
            </div>

            {bcsValue !== null && (
              <div className="pt-3 border-t border-outline flex flex-col gap-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <span className="text-[12px] font-bold text-on-surface">
                      {t('cats.bcsTitle')}
                    </span>
                    <button
                      type="button"
                      aria-label={t('cats.bcsHelp')}
                      onClick={() => setShowBcsGuide(true)}
                      className="text-on-surface-variant hover:text-primary"
                    >
                      <HelpCircle className="w-4 h-4" aria-hidden="true" />
                    </button>
                  </div>
                  <span
                    className={`px-2.5 py-0.5 rounded-full text-[12px] font-bold tabular-nums ${bcsBadgeClass}`}
                  >
                    {bcsValue >= 7
                      ? t('cats.bcsOverweight', { value: bcsValue })
                      : bcsValue <= 3
                        ? t('cats.bcsLean', { value: bcsValue })
                        : t('cats.bcsIdeal', { value: bcsValue })}
                  </span>
                </div>
                <div
                  className="grid grid-cols-9 gap-1 items-end pt-1"
                  aria-label={`BCS ${bcsValue}/9`}
                >
                  {[1, 2, 3, 4, 5, 6, 7, 8, 9].map((step) => {
                    const active = step === bcsValue;
                    const heights = ['h-4', 'h-4', 'h-5', 'h-5', 'h-6', 'h-6', 'h-7', 'h-7', 'h-8'];
                    const tone = active
                      ? step >= 7
                        ? 'bg-caution text-white font-bold'
                        : step <= 3
                          ? 'bg-critical text-white font-bold'
                          : 'bg-safe text-white font-bold'
                      : step === 5
                        ? 'bg-safe-container text-on-safe-container'
                        : 'bg-surface-variant text-on-surface-variant';
                    return (
                      <div
                        key={step}
                        className={`${heights[step - 1]} rounded-sm flex items-center justify-center text-[12px] tabular-nums ${tone}`}
                      >
                        {step}
                      </div>
                    );
                  })}
                </div>
                <span className="text-[13px] text-on-surface-variant">
                  {bcsValue >= 7
                    ? t('cats.bcsNoteOverweight')
                    : bcsValue <= 3
                      ? t('cats.bcsNoteLean')
                      : t('cats.bcsNoteIdeal')}
                </span>
              </div>
            )}
          </article>

          <section className="bg-surface border border-outline rounded-md p-4 shadow-card flex flex-col gap-2">
            <h2 className="font-headline text-[16px] font-semibold text-on-surface">
              {t('cats.trendTitle')}
            </h2>
            <WeightChart
              records={weights}
              idealWeight={activeCat.ideal_weight_kg}
              lang={i18n.language}
            />
          </section>

          <button
            type="button"
            onClick={() => setShowCheckinModal(true)}
            className="w-full py-3.5 px-4 rounded-full bg-primary text-on-primary font-bold text-[14px] shadow-card flex items-center justify-center gap-2"
          >
            <PlusCircle className="w-5 h-5" aria-hidden="true" />
            <span>{t('cats.registerCheckin')}</span>
          </button>

          <section className="flex flex-col gap-2.5">
            <h2 className="font-headline text-[16px] font-semibold text-on-surface">
              {t('cats.recentCheckins')}
            </h2>
            {weights.length === 0 ? (
              <p className="text-[13px] text-on-surface-variant bg-surface border border-outline rounded-md p-4">
                {t('cats.noCheckins')}
              </p>
            ) : (
              weights.slice(0, 5).map((rec) => {
                const badgeTone =
                  rec.clinical_alert_level === 'high'
                    ? 'bg-critical-container text-on-critical-container'
                    : rec.clinical_alert_level === 'watch' || rec.clinical_alert_level === 'moderate'
                      ? 'bg-caution-container text-on-caution-container'
                      : 'bg-safe-container text-on-safe-container';
                return (
                  <article
                    key={rec.id}
                    className="bg-surface border border-outline rounded-md p-3.5 flex flex-col gap-2"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-[13px] text-on-surface-variant tabular-nums">
                        {new Date(rec.recorded_at).toLocaleDateString(
                          i18n.language === 'en' ? 'en-US' : 'pt-BR',
                          { day: '2-digit', month: 'short' },
                        )}
                        {rec.context ? ` • ${labelFor('checkIn.contexts', rec.context)}` : ''}
                      </span>
                      <span className="font-headline text-[16px] font-semibold tabular-nums">
                        {formatWeight(rec.weight_kg, i18n.language)} kg
                      </span>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      <span className={`px-2.5 py-0.5 rounded-full text-[12px] font-bold ${badgeTone}`}>
                        {t(`cats.alertLevels.${rec.clinical_alert_level}`)}
                      </span>
                      {rec.appetite && (
                        <span className="px-2.5 py-0.5 rounded-full bg-surface-variant text-on-surface text-[12px] font-semibold">
                          {t('cats.appetite')}: {labelFor('checkIn.appetites', rec.appetite)}
                        </span>
                      )}
                      {rec.energy && (
                        <span className="px-2.5 py-0.5 rounded-full bg-surface-variant text-on-surface text-[12px] font-semibold">
                          {t('cats.energy')}: {labelFor('checkIn.energies', rec.energy)}
                        </span>
                      )}
                    </div>
                  </article>
                );
              })
            )}
          </section>

          <div
            role="note"
            className="bg-caution-container border border-outline rounded-md p-3.5 flex items-center gap-2.5 text-on-caution-container"
          >
            <Lightbulb className="w-5 h-5 text-caution shrink-0" aria-hidden="true" />
            <p className="text-[13px]">{t('cats.tipFasting')}</p>
          </div>
        </>
      )}

      {formMode && (
        <CatFormModal
          mode={formMode}
          cat={activeCat}
          onClose={() => setFormMode(null)}
          onSaved={async (catId, toastMsg) => {
            await refreshCats(catId);
            setFormMode(null);
            showToast(toastMsg);
          }}
          onDeleted={async (toastMsg) => {
            setFormMode(null);
            await refreshCats();
            showToast(toastMsg, 'info');
          }}
        />
      )}

      {showAvatarModal && activeCat && (
        <AvatarPickerModal
          cat={activeCat}
          saving={saving}
          onSelect={(key) => void handleUpdateAvatar(key)}
          onClose={() => setShowAvatarModal(false)}
        />
      )}

      {showBcsGuide && <BcsGuideModal onClose={() => setShowBcsGuide(false)} />}

      {showCheckinModal && activeCat && (
        <CheckinModal
          cat={activeCat}
          onClose={() => setShowCheckinModal(false)}
          onSaved={async () => {
            await Promise.all([refreshCats(activeCat.id), loadWeights(activeCat.id)]);
            setShowCheckinModal(false);
            showToast(t('cats.toastCheckin'));
          }}
        />
      )}
    </section>
  );
}
