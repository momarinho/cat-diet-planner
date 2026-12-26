import { Trash2, X } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '../../api/client';
import { CAT_AVATARS, type CatAvatarKey } from '../../context/AppContext';
import type { ActivityLevel, Cat, CatSex, DietGoal, LifeStage } from '../../types/api';

interface CatFormModalProps {
  mode: 'create' | 'edit';
  cat: Cat | null;
  onClose: () => void;
  onSaved: (catId: string, toastMsg: string) => Promise<void>;
  onDeleted: (toastMsg: string) => Promise<void>;
}

export function CatFormModal({ mode, cat, onClose, onSaved, onDeleted }: CatFormModalProps) {
  const { t } = useTranslation();
  const isEdit = mode === 'edit' && cat !== null;

  const [name, setName] = useState(isEdit ? cat.name : '');
  const [avatarKey, setAvatarKey] = useState<CatAvatarKey>(
    isEdit ? ((cat.avatar_key as CatAvatarKey | null) ?? 'orange_tabby') : 'orange_tabby',
  );
  const [breed, setBreed] = useState(isEdit ? (cat.breed ?? '') : 'SRD');
  const [sex, setSex] = useState<CatSex>(isEdit ? cat.sex : 'male');
  const [ageMonths, setAgeMonths] = useState(isEdit ? String(cat.age_months) : '48');
  const [weightKg, setWeightKg] = useState(isEdit ? String(cat.weight_kg) : '4.8');
  const [idealWeightKg, setIdealWeightKg] = useState(
    isEdit ? (cat.ideal_weight_kg !== null ? String(cat.ideal_weight_kg) : '') : '4.2',
  );
  const [bcs, setBcs] = useState(isEdit ? (cat.bcs !== null ? String(cat.bcs) : '') : '7');
  const [neutered, setNeutered] = useState(isEdit ? cat.neutered : true);
  const [lifeStage, setLifeStage] = useState<LifeStage>(isEdit ? cat.life_stage : 'adult');
  const [goal, setGoal] = useState<DietGoal>(isEdit ? cat.goal : 'loss');
  const [activityLevel, setActivityLevel] = useState<ActivityLevel>(
    isEdit ? cat.activity_level : 'sedentary',
  );
  const [mealsPerDay, setMealsPerDay] = useState(
    isEdit ? String(cat.preferred_meals_per_day) : '3',
  );
  const [conditions, setConditions] = useState(
    isEdit ? cat.clinical_conditions.join(', ') : '',
  );
  const [restrictions, setRestrictions] = useState(isEdit ? cat.restrictions.join(', ') : '');
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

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
      if (isEdit) {
        await api.updateCat(cat.id, payload);
        await onSaved(cat.id, t('cats.toastUpdated', { name: payload.name }));
      } else {
        const created = await api.createCat(payload);
        await onSaved(created.id, t('cats.toastCreated', { name: created.name }));
      }
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Error');
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteCat = async () => {
    if (!cat) return;
    setSaving(true);
    try {
      const deletedName = cat.name;
      await api.deleteCat(cat.id);
      await onDeleted(t('cats.toastDeleted', { name: deletedName }));
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-end justify-center">
      <form
        onSubmit={handleSubmitCat}
        className="w-full max-w-[430px] bg-surface rounded-t-lg p-5 max-h-[88vh] overflow-y-auto flex flex-col gap-3 border-t border-outline"
      >
        <div className="flex items-center justify-between">
          <h2 className="font-headline text-[18px] font-semibold">
            {mode === 'edit' ? t('cats.modalEditTitle') : t('cats.modalCreateTitle')}
          </h2>
          <button type="button" onClick={onClose} aria-label={t('common.close')}>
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

        {isEdit && (
          <div className="pt-2 border-t border-outline flex flex-col gap-2">
            {confirmDelete ? (
              <div className="rounded-md bg-critical-container border border-critical p-3 flex flex-col gap-2">
                <p className="text-[13px] text-on-critical-container font-semibold">
                  {t('cats.deleteConfirmText', { name: cat.name })}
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
  );
}
