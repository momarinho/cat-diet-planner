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
  Trash2,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';

import { api } from '../api/client';
import { avatarForCat, CAT_AVATARS, useAppContext, type CatAvatarKey } from '../context/AppContext';
import type { ActivityLevel, CatSex, DietGoal, LifeStage, WeightRecord } from '../types/api';

function formatWeight(value: number, lang: string): string {
  return value.toLocaleString(lang === 'en' ? 'en-US' : 'pt-BR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function WeightChart({
  records,
  idealWeight,
  lang,
}: {
  records: WeightRecord[];
  idealWeight: number | null;
  lang: string;
}) {
  const { t } = useTranslation();
  const chronological = [...records].reverse();

  if (chronological.length < 2) {
    return (
      <p className="text-[13px] text-on-surface-variant py-4 text-center">
        {t('cats.trendEmpty')}
      </p>
    );
  }

  const values = chronological.map((r) => r.weight_kg);
  if (idealWeight !== null) values.push(idealWeight);
  const minVal = Math.min(...values) - 0.3;
  const maxVal = Math.max(...values) + 0.3;
  const span = Math.max(maxVal - minVal, 0.5);

  const width = 320;
  const height = 128;
  const padX = 28;
  const padTop = 18;
  const padBottom = 26;
  const plotW = width - padX * 2;
  const plotH = height - padTop - padBottom;

  const toX = (idx: number) =>
    chronological.length === 1 ? width / 2 : padX + (idx / (chronological.length - 1)) * plotW;
  const toY = (val: number) => padTop + ((maxVal - val) / span) * plotH;

  const linePath = chronological
    .map((r, i) => `${i === 0 ? 'M' : 'L'} ${toX(i).toFixed(1)} ${toY(r.weight_kg).toFixed(1)}`)
    .join(' ');
  const targetY = idealWeight !== null ? toY(idealWeight) : null;

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-32">
      {targetY !== null && (
        <>
          <line
            x1={padX}
            y1={targetY}
            x2={width - padX}
            y2={targetY}
            stroke="#2F7D63"
            strokeWidth="1.5"
            strokeDasharray="5 4"
          />
          <rect
            x={width - 108}
            y={Math.max(2, targetY - 18)}
            width="84"
            height="17"
            rx="8.5"
            fill="#E3F4EC"
          />
          <text
            x={width - 66}
            y={Math.max(13, targetY - 6)}
            textAnchor="middle"
            fill="#176B52"
            fontSize="10"
            fontWeight="700"
          >
            {t('cats.trendTarget', {
              value: idealWeight?.toFixed(1).replace('.', lang === 'en' ? '.' : ','),
            })}
          </text>
        </>
      )}
      <path
        d={linePath}
        fill="none"
        stroke="#E07A5F"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {chronological.map((r, i) => (
        <circle
          key={r.id}
          cx={toX(i)}
          cy={toY(r.weight_kg)}
          r={i === chronological.length - 1 ? 5 : 3.5}
          fill={i === chronological.length - 1 ? '#E07A5F' : '#FFFFFF'}
          stroke={i === chronological.length - 1 ? '#FFFFFF' : '#E07A5F'}
          strokeWidth="2"
        />
      ))}
    </svg>
  );
}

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
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Create/Edit cat form state
  const [name, setName] = useState('');
  const [avatarKey, setAvatarKey] = useState<CatAvatarKey>('orange_tabby');
  const [breed, setBreed] = useState('SRD');
  const [sex, setSex] = useState<CatSex>('male');
  const [ageMonths, setAgeMonths] = useState('48');
  const [weightKg, setWeightKg] = useState('4.8');
  const [idealWeightKg, setIdealWeightKg] = useState('4.2');
  const [bcs, setBcs] = useState('7');
  const [neutered, setNeutered] = useState(true);
  const [lifeStage, setLifeStage] = useState<LifeStage>('adult');
  const [goal, setGoal] = useState<DietGoal>('loss');
  const [activityLevel, setActivityLevel] = useState<ActivityLevel>('sedentary');
  const [mealsPerDay, setMealsPerDay] = useState('3');
  const [conditions, setConditions] = useState('');
  const [restrictions, setRestrictions] = useState('');

  // Check-in form state
  const [checkinWeight, setCheckinWeight] = useState('4.8');
  const [appetite, setAppetite] = useState('normal');
  const [vomit, setVomit] = useState('none');
  const [energy, setEnergy] = useState('normal');
  const [context, setContext] = useState('fasting');
  const [notes, setNotes] = useState('');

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
      setCheckinWeight(String(activeCat.weight_kg));
      void loadWeights(activeCat.id);
    } else {
      setWeights([]);
    }
  }, [activeCat, loadWeights]);

  const openCreateModal = () => {
    setFormError(null);
    setConfirmDelete(false);
    setName('');
    setAvatarKey('orange_tabby');
    setBreed('SRD');
    setSex('male');
    setAgeMonths('48');
    setWeightKg('4.8');
    setIdealWeightKg('4.2');
    setBcs('7');
    setNeutered(true);
    setLifeStage('adult');
    setGoal('loss');
    setActivityLevel('sedentary');
    setMealsPerDay('3');
    setConditions('');
    setRestrictions('');
    setFormMode('create');
  };

  const openEditModal = () => {
    if (!activeCat) return;
    setFormError(null);
    setConfirmDelete(false);
    setName(activeCat.name);
    setAvatarKey((activeCat.avatar_key as CatAvatarKey | null) ?? 'orange_tabby');
    setBreed(activeCat.breed ?? '');
    setSex(activeCat.sex);
    setAgeMonths(String(activeCat.age_months));
    setWeightKg(String(activeCat.weight_kg));
    setIdealWeightKg(activeCat.ideal_weight_kg !== null ? String(activeCat.ideal_weight_kg) : '');
    setBcs(activeCat.bcs !== null ? String(activeCat.bcs) : '');
    setNeutered(activeCat.neutered);
    setLifeStage(activeCat.life_stage);
    setGoal(activeCat.goal);
    setActivityLevel(activeCat.activity_level);
    setMealsPerDay(String(activeCat.preferred_meals_per_day));
    setConditions(activeCat.clinical_conditions.join(', '));
    setRestrictions(activeCat.restrictions.join(', '));
    setFormMode('edit');
  };

  const handleSubmitCat = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setFormError(null);
    const payload = {
      name: name.trim(),
      avatar_key: avatarKey,
      sex,
      breed: breed.trim() || null,
      age_months: Number(ageMonths),
      weight_kg: Number(weightKg.replace(',', '.')),
      ideal_weight_kg: idealWeightKg ? Number(idealWeightKg.replace(',', '.')) : null,
      bcs: bcs ? Number(bcs) : null,
      neutered,
      life_stage: lifeStage,
      goal,
      activity_level: activityLevel,
      preferred_meals_per_day: Number(mealsPerDay),
      clinical_conditions: conditions
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
      restrictions: restrictions
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
    };
    try {
      if (formMode === 'edit' && activeCat) {
        await api.updateCat(activeCat.id, payload);
        await refreshCats(activeCat.id);
        showToast(t('cats.toastUpdated', { name: payload.name }));
      } else {
        const created = await api.createCat(payload);
        await refreshCats(created.id);
        showToast(t('cats.toastCreated', { name: created.name }));
      }
      setFormMode(null);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Error');
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteCat = async () => {
    if (!activeCat) return;
    setSaving(true);
    try {
      const deletedName = activeCat.name;
      await api.deleteCat(activeCat.id);
      setFormMode(null);
      setConfirmDelete(false);
      await refreshCats();
      showToast(t('cats.toastDeleted', { name: deletedName }), 'info');
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Error');
    } finally {
      setSaving(false);
    }
  };

  const handleLoadDemo = async () => {
    setSaving(true);
    setFormError(null);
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
      setFormError(err instanceof Error ? err.message : 'Error');
    } finally {
      setSaving(false);
    }
  };

  const handleCheckin = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeCat) return;
    setSaving(true);
    setFormError(null);
    try {
      await api.createWeight(activeCat.id, {
        weight_kg: Number(checkinWeight.replace(',', '.')),
        appetite,
        vomit,
        energy,
        context,
        notes: notes.trim() || null,
      });
      await Promise.all([refreshCats(activeCat.id), loadWeights(activeCat.id)]);
      setNotes('');
      setShowCheckinModal(false);
      showToast(t('cats.toastCheckin'));
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Error');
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
          onClick={openCreateModal}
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
          onClick={openCreateModal}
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
          <div className="flex flex-col gap-2 w-full pt-1">
            <button
              type="button"
              onClick={openCreateModal}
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
                  onClick={openEditModal}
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
            onClick={() => {
              setFormError(null);
              setCheckinWeight(String(activeCat.weight_kg));
              setShowCheckinModal(true);
            }}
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

      {/* Create / Edit Cat Bottom Sheet */}
      {formMode && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-end justify-center">
          <form
            onSubmit={handleSubmitCat}
            className="w-full max-w-[430px] bg-surface rounded-t-lg p-5 max-h-[88vh] overflow-y-auto flex flex-col gap-3 border-t border-outline"
          >
            <div className="flex items-center justify-between">
              <h2 className="font-headline text-[18px] font-semibold">
                {formMode === 'edit' ? t('cats.modalEditTitle') : t('cats.modalCreateTitle')}
              </h2>
              <button
                type="button"
                onClick={() => setFormMode(null)}
                aria-label={t('common.close')}
              >
                <X className="w-5 h-5 text-on-surface-variant" />
              </button>
            </div>
            {formError && (
              <p className="text-[13px] text-on-critical-container bg-critical-container rounded p-2">
                {formError}
              </p>
            )}
            <div className="flex flex-col gap-1.5">
              <span className="text-[12px] font-bold text-on-surface">{t('cats.avatarLabel')}</span>
              <div className="grid grid-cols-4 gap-2">
                {CAT_AVATARS.map((item) => {
                  const selected = avatarKey === item.key;
                  return (
                    <button
                      key={item.key}
                      type="button"
                      aria-pressed={selected}
                      onClick={() => setAvatarKey(item.key)}
                      className={`flex flex-col items-center gap-1 p-1.5 rounded-md border transition-colors ${
                        selected
                          ? 'border-primary bg-primary-container'
                          : 'border-outline bg-surface hover:bg-surface-variant'
                      }`}
                    >
                      <img
                        src={item.src}
                        alt={t(`cats.avatars.${item.key}`)}
                        className="w-11 h-11 rounded-full object-cover"
                      />
                      <span className="text-[10px] font-bold text-on-surface leading-tight text-center">
                        {t(`cats.avatars.${item.key}`)}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <label className="col-span-2 flex flex-col gap-1 text-[12px] font-bold">
                {t('cats.name')}
                <input
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="rounded border border-outline-variant px-3 py-2 text-[14px]"
                />
              </label>
              <label className="flex flex-col gap-1 text-[12px] font-bold">
                {t('cats.breed')}
                <input
                  value={breed}
                  onChange={(e) => setBreed(e.target.value)}
                  className="rounded border border-outline-variant px-3 py-2 text-[14px]"
                />
              </label>
              <label className="flex flex-col gap-1 text-[12px] font-bold">
                {t('cats.ageMonths')}
                <input
                  type="number"
                  min={1}
                  max={240}
                  required
                  value={ageMonths}
                  onChange={(e) => setAgeMonths(e.target.value)}
                  className="rounded border border-outline-variant px-3 py-2 text-[14px]"
                />
              </label>
              <label className="flex flex-col gap-1 text-[12px] font-bold">
                {t('cats.weightKg')}
                <input
                  type="number"
                  step="0.05"
                  min={0.5}
                  max={20}
                  required
                  value={weightKg}
                  onChange={(e) => setWeightKg(e.target.value)}
                  className="rounded border border-outline-variant px-3 py-2 text-[14px]"
                />
              </label>
              <label className="flex flex-col gap-1 text-[12px] font-bold">
                {t('cats.idealWeightKg')}
                <input
                  type="number"
                  step="0.05"
                  min={0.5}
                  max={20}
                  value={idealWeightKg}
                  onChange={(e) => setIdealWeightKg(e.target.value)}
                  className="rounded border border-outline-variant px-3 py-2 text-[14px]"
                />
              </label>
              <label className="flex flex-col gap-1 text-[12px] font-bold">
                BCS (1–9)
                <input
                  type="number"
                  min={1}
                  max={9}
                  value={bcs}
                  onChange={(e) => setBcs(e.target.value)}
                  className="rounded border border-outline-variant px-3 py-2 text-[14px]"
                />
              </label>
              <label className="flex flex-col gap-1 text-[12px] font-bold">
                {t('cats.mealsPerDay')}
                <input
                  type="number"
                  min={2}
                  max={6}
                  value={mealsPerDay}
                  onChange={(e) => setMealsPerDay(e.target.value)}
                  className="rounded border border-outline-variant px-3 py-2 text-[14px]"
                />
              </label>
              <label className="flex flex-col gap-1 text-[12px] font-bold">
                {t('common.sex')}
                <select
                  value={sex}
                  onChange={(e) => setSex(e.target.value as CatSex)}
                  className="rounded border border-outline-variant px-2 py-2 text-[14px] bg-surface"
                >
                  <option value="male">{t('common.male')}</option>
                  <option value="female">{t('common.female')}</option>
                  <option value="unknown">{t('common.unknown')}</option>
                </select>
              </label>
              <label className="flex flex-col gap-1 text-[12px] font-bold">
                {t('cats.goal')}
                <select
                  value={goal}
                  onChange={(e) => setGoal(e.target.value as DietGoal)}
                  className="rounded border border-outline-variant px-2 py-2 text-[14px] bg-surface"
                >
                  <option value="maintenance">{t('goals.maintenance')}</option>
                  <option value="loss">{t('goals.loss')}</option>
                  <option value="gain">{t('goals.gain')}</option>
                  <option value="recovery">{t('goals.recovery')}</option>
                  <option value="senior_support">{t('goals.senior_support')}</option>
                </select>
              </label>
              <label className="flex flex-col gap-1 text-[12px] font-bold">
                {t('common.lifeStage')}
                <select
                  value={lifeStage}
                  onChange={(e) => setLifeStage(e.target.value as LifeStage)}
                  className="rounded border border-outline-variant px-2 py-2 text-[14px] bg-surface"
                >
                  <option value="kitten_young">{t('lifeStages.kitten_young')}</option>
                  <option value="kitten_older">{t('lifeStages.kitten_older')}</option>
                  <option value="adult">{t('lifeStages.adult')}</option>
                  <option value="senior">{t('lifeStages.senior')}</option>
                </select>
              </label>
              <label className="flex flex-col gap-1 text-[12px] font-bold">
                {t('common.activity')}
                <select
                  value={activityLevel}
                  onChange={(e) => setActivityLevel(e.target.value as ActivityLevel)}
                  className="rounded border border-outline-variant px-2 py-2 text-[14px] bg-surface"
                >
                  <option value="sedentary">{t('activityLevels.sedentary')}</option>
                  <option value="moderate">{t('activityLevels.moderate')}</option>
                  <option value="active">{t('activityLevels.active')}</option>
                </select>
              </label>
              <label className="col-span-2 flex items-center gap-2 text-[13px] font-bold">
                <input
                  type="checkbox"
                  checked={neutered}
                  onChange={(e) => setNeutered(e.target.checked)}
                />
                {t('common.neutered')}
              </label>
              <label className="col-span-2 flex flex-col gap-1 text-[12px] font-bold">
                {t('cats.conditions')}
                <input
                  value={conditions}
                  onChange={(e) => setConditions(e.target.value)}
                  placeholder="urinary, ckd"
                  className="rounded border border-outline-variant px-3 py-2 text-[14px]"
                />
              </label>
              <label className="col-span-2 flex flex-col gap-1 text-[12px] font-bold">
                {t('cats.restrictions')}
                <input
                  value={restrictions}
                  onChange={(e) => setRestrictions(e.target.value)}
                  placeholder="frango"
                  className="rounded border border-outline-variant px-3 py-2 text-[14px]"
                />
              </label>
            </div>
            <button
              type="submit"
              disabled={saving}
              className="w-full py-3 rounded-full bg-primary text-on-primary font-bold text-[14px] mt-1 disabled:opacity-60"
            >
              {saving ? t('common.loading') : t('common.save')}
            </button>

            {formMode === 'edit' && activeCat && (
              <div className="pt-2 border-t border-outline flex flex-col gap-2">
                {confirmDelete ? (
                  <div className="rounded-md bg-critical-container border border-critical p-3 flex flex-col gap-2">
                    <p className="text-[13px] text-on-critical-container font-semibold">
                      {t('cats.deleteConfirmText', { name: activeCat.name })}
                    </p>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={saving}
                        onClick={() => void handleDeleteCat()}
                        className="flex-1 py-2 rounded-full bg-critical text-white text-[13px] font-bold"
                      >
                        {t('common.confirmDelete')}
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmDelete(false)}
                        className="flex-1 py-2 rounded-full bg-surface text-on-surface text-[13px] font-bold border border-outline"
                      >
                        {t('common.cancel')}
                      </button>
                    </div>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => setConfirmDelete(true)}
                    className="w-full inline-flex items-center justify-center gap-1.5 py-2.5 rounded-full bg-surface-variant text-critical text-[13px] font-bold hover:bg-critical-container"
                  >
                    <Trash2 className="w-4 h-4" aria-hidden="true" />
                    <span>{t('common.delete')}</span>
                  </button>
                )}
              </div>
            )}
          </form>
        </div>
      )}

      {/* Change Avatar Bottom Sheet */}
      {showAvatarModal && activeCat && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-end justify-center">
          <div className="w-full max-w-[430px] bg-surface rounded-t-lg p-5 flex flex-col gap-3.5 border-t border-outline">
            <div className="flex items-center justify-between">
              <h2 className="font-headline text-[18px] font-semibold">
                {t('cats.changeAvatar')} — {activeCat.name}
              </h2>
              <button
                type="button"
                onClick={() => setShowAvatarModal(false)}
                aria-label={t('common.close')}
              >
                <X className="w-5 h-5 text-on-surface-variant" />
              </button>
            </div>
            <div className="grid grid-cols-4 gap-2.5">
              {CAT_AVATARS.map((item) => {
                const selected = activeCat.avatar_key === item.key;
                return (
                  <button
                    key={item.key}
                    type="button"
                    disabled={saving}
                    aria-pressed={selected}
                    onClick={() => void handleUpdateAvatar(item.key)}
                    className={`flex flex-col items-center gap-1 p-2 rounded-md border transition-colors ${
                      selected
                        ? 'border-primary bg-primary-container'
                        : 'border-outline bg-surface hover:bg-surface-variant'
                    }`}
                  >
                    <img
                      src={item.src}
                      alt={t(`cats.avatars.${item.key}`)}
                      className="w-12 h-12 rounded-full object-cover"
                    />
                    <span className="text-[11px] font-bold text-on-surface leading-tight text-center">
                      {t(`cats.avatars.${item.key}`)}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {/* BCS Guide Bottom Sheet */}
      {showBcsGuide && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-end justify-center">
          <div className="w-full max-w-[430px] bg-surface rounded-t-lg p-5 flex flex-col gap-3 border-t border-outline">
            <div className="flex items-center justify-between">
              <h2 className="font-headline text-[18px] font-semibold">{t('cats.bcsGuideTitle')}</h2>
              <button
                type="button"
                onClick={() => setShowBcsGuide(false)}
                aria-label={t('common.close')}
              >
                <X className="w-5 h-5 text-on-surface-variant" />
              </button>
            </div>
            <div className="flex flex-col gap-2 text-[13px]">
              <div className="p-3 rounded-md bg-critical-container text-on-critical-container">
                {t('cats.bcsGuide.lean')}
              </div>
              <div className="p-3 rounded-md bg-safe-container text-on-safe-container">
                {t('cats.bcsGuide.ideal')}
              </div>
              <div className="p-3 rounded-md bg-caution-container text-on-caution-container">
                {t('cats.bcsGuide.overweight')}
              </div>
              <div className="p-3 rounded-md bg-critical-container text-on-critical-container">
                {t('cats.bcsGuide.obese')}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Check-in Bottom Sheet */}
      {showCheckinModal && activeCat && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-end justify-center">
          <form
            onSubmit={handleCheckin}
            className="w-full max-w-[430px] bg-surface rounded-t-lg p-5 flex flex-col gap-3 border-t border-outline"
          >
            <div className="flex items-center justify-between">
              <h2 className="font-headline text-[18px] font-semibold">
                {t('cats.modalCheckinTitle')} — {activeCat.name}
              </h2>
              <button
                type="button"
                onClick={() => setShowCheckinModal(false)}
                aria-label={t('common.close')}
              >
                <X className="w-5 h-5 text-on-surface-variant" />
              </button>
            </div>
            {formError && (
              <p className="text-[13px] text-on-critical-container bg-critical-container rounded p-2">
                {formError}
              </p>
            )}
            <div className="grid grid-cols-2 gap-2.5">
              <label className="flex flex-col gap-1 text-[12px] font-bold">
                {t('cats.weightKg')}
                <input
                  type="number"
                  step="0.01"
                  min={0.5}
                  max={20}
                  required
                  value={checkinWeight}
                  onChange={(e) => setCheckinWeight(e.target.value)}
                  className="rounded border border-outline-variant px-3 py-2 text-[14px]"
                />
              </label>
              <label className="flex flex-col gap-1 text-[12px] font-bold">
                {t('cats.context')}
                <select
                  value={context}
                  onChange={(e) => setContext(e.target.value)}
                  className="rounded border border-outline-variant px-2 py-2 text-[14px] bg-surface"
                >
                  <option value="fasting">{t('checkIn.contexts.fasting')}</option>
                  <option value="after_meal">{t('checkIn.contexts.after_meal')}</option>
                  <option value="different_scale">{t('checkIn.contexts.different_scale')}</option>
                </select>
              </label>
              <label className="flex flex-col gap-1 text-[12px] font-bold">
                {t('cats.appetite')}
                <select
                  value={appetite}
                  onChange={(e) => setAppetite(e.target.value)}
                  className="rounded border border-outline-variant px-2 py-2 text-[14px] bg-surface"
                >
                  <option value="normal">{t('checkIn.appetites.normal')}</option>
                  <option value="reduced">{t('checkIn.appetites.reduced')}</option>
                  <option value="poor">{t('checkIn.appetites.poor')}</option>
                  <option value="high">{t('checkIn.appetites.high')}</option>
                </select>
              </label>
              <label className="flex flex-col gap-1 text-[12px] font-bold">
                {t('cats.vomit')}
                <select
                  value={vomit}
                  onChange={(e) => setVomit(e.target.value)}
                  className="rounded border border-outline-variant px-2 py-2 text-[14px] bg-surface"
                >
                  <option value="none">{t('checkIn.vomits.none')}</option>
                  <option value="occasional">{t('checkIn.vomits.occasional')}</option>
                  <option value="frequent">{t('checkIn.vomits.frequent')}</option>
                </select>
              </label>
              <label className="col-span-2 flex flex-col gap-1 text-[12px] font-bold">
                {t('cats.energy')}
                <select
                  value={energy}
                  onChange={(e) => setEnergy(e.target.value)}
                  className="rounded border border-outline-variant px-2 py-2 text-[14px] bg-surface"
                >
                  <option value="normal">{t('checkIn.energies.normal')}</option>
                  <option value="high">{t('checkIn.energies.high')}</option>
                  <option value="low">{t('checkIn.energies.low')}</option>
                </select>
              </label>
              <label className="col-span-2 flex flex-col gap-1 text-[12px] font-bold">
                {t('cats.notes')}
                <input
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="rounded border border-outline-variant px-3 py-2 text-[14px]"
                />
              </label>
            </div>
            <button
              type="submit"
              disabled={saving}
              className="w-full py-3 rounded-full bg-primary text-on-primary font-bold text-[14px] disabled:opacity-60"
            >
              {saving ? t('common.loading') : t('cats.saveCheckin')}
            </button>
          </form>
        </div>
      )}
    </section>
  );
}
