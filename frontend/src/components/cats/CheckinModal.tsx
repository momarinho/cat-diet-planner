import { X } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '../../api/client';
import type { Cat } from '../../types/api';

interface CheckinModalProps {
  cat: Cat;
  onClose: () => void;
  onSaved: () => Promise<void>;
}

export function CheckinModal({ cat, onClose, onSaved }: CheckinModalProps) {
  const { t } = useTranslation();
  const [checkinWeight, setCheckinWeight] = useState(String(cat.weight_kg));
  const [appetite, setAppetite] = useState('normal');
  const [vomit, setVomit] = useState('none');
  const [energy, setEnergy] = useState('normal');
  const [context, setContext] = useState('fasting');
  const [notes, setNotes] = useState('');
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const handleCheckin = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setFormError(null);
    try {
      await api.createWeight(cat.id, {
        weight_kg: Number(checkinWeight.replace(',', '.')),
        appetite,
        vomit,
        energy,
        context,
        notes: notes.trim() || null,
      });
      await onSaved();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-end justify-center">
      <form
        onSubmit={handleCheckin}
        className="w-full max-w-[430px] bg-surface rounded-t-lg p-5 flex flex-col gap-3 border-t border-outline"
      >
        <div className="flex items-center justify-between">
          <h2 className="font-headline text-[18px] font-semibold">
            {t('cats.modalCheckinTitle')} — {cat.name}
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
  );
}
