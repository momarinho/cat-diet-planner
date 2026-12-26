import { Camera, Sparkles, X } from 'lucide-react';
import { useState, type ChangeEvent, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '../../api/client';
import type { FoodCategory, FoodItem, LabelParseResponse } from '../../types/api';

interface CustomFoodModalProps {
  onClose: () => void;
  onCreated: (created: FoodItem) => Promise<void>;
}

export function CustomFoodModal({ onClose, onCreated }: CustomFoodModalProps) {
  const { t } = useTranslation();

  const [customName, setCustomName] = useState('');
  const [customBrand, setCustomBrand] = useState('');
  const [customCategory, setCustomCategory] = useState<FoodCategory>('dry');
  const [customKcal, setCustomKcal] = useState('');
  const [customProtein, setCustomProtein] = useState('');
  const [customFat, setCustomFat] = useState('');
  const [customMoisture, setCustomMoisture] = useState('');
  const [customFiber, setCustomFiber] = useState('');
  const [customPhos, setCustomPhos] = useState('');
  const [customSodium, setCustomSodium] = useState('');
  const [customIngredients, setCustomIngredients] = useState('');
  const [customComplete, setCustomComplete] = useState(true);
  const [customError, setCustomError] = useState<string | null>(null);
  const [savingCustom, setSavingCustom] = useState(false);
  const [labelRawText, setLabelRawText] = useState('');
  const [parsingLabel, setParsingLabel] = useState(false);
  const [labelPreview, setLabelPreview] = useState<LabelParseResponse | null>(null);

  const applyParsedLabel = (parsed: LabelParseResponse) => {
    setLabelPreview(parsed);
    if (parsed.raw_text) setLabelRawText(parsed.raw_text);
    if (parsed.name && !customName.trim()) setCustomName(parsed.name);
    if (parsed.category) setCustomCategory(parsed.category);
    if (parsed.kcal_per_100g !== null) setCustomKcal(String(parsed.kcal_per_100g));
    if (parsed.protein_pct !== null) setCustomProtein(String(parsed.protein_pct));
    if (parsed.fat_pct !== null) setCustomFat(String(parsed.fat_pct));
    if (parsed.moisture_pct !== null) setCustomMoisture(String(parsed.moisture_pct));
    if (parsed.fiber_pct !== null) setCustomFiber(String(parsed.fiber_pct));
    if (parsed.phosphorus_pct !== null) setCustomPhos(String(parsed.phosphorus_pct));
    if (parsed.sodium_mg_per_100g !== null) setCustomSodium(String(parsed.sodium_mg_per_100g));
    if (parsed.ingredients_raw) setCustomIngredients(parsed.ingredients_raw);
    if (parsed.toxic_detected) {
      setCustomError(
        t('foods.custom.toxicError', { item: parsed.toxic_term ?? 'toxic ingredient' }),
      );
    } else {
      setCustomError(null);
    }
  };

  const handleParseLabelText = async () => {
    if (!labelRawText.trim()) return;
    setParsingLabel(true);
    setCustomError(null);
    try {
      const parsed = await api.parseFoodLabel({ raw_text: labelRawText.trim() });
      applyParsedLabel(parsed);
    } catch (err) {
      setCustomError(err instanceof Error ? err.message : 'Label parse error');
    } finally {
      setParsingLabel(false);
    }
  };

  const handleLabelImageChange = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      setCustomError(t('foods.custom.imageTooLarge'));
      return;
    }
    setParsingLabel(true);
    setCustomError(null);
    try {
      const dataUrl = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result));
        reader.onerror = () => reject(new Error('Failed to read image'));
        reader.readAsDataURL(file);
      });
      const parsed = await api.parseFoodLabel({ image_base64: dataUrl });
      applyParsedLabel(parsed);
    } catch (err) {
      setCustomError(err instanceof Error ? err.message : 'OCR error');
    } finally {
      setParsingLabel(false);
    }
  };

  const handleCreateCustomFood = async (e: FormEvent) => {
    e.preventDefault();
    setSavingCustom(true);
    setCustomError(null);
    try {
      const created = await api.createFood({
        name: customName.trim(),
        brand: customBrand.trim() || null,
        category: customCategory,
        kcal_per_100g: Number(customKcal.replace(',', '.')),
        protein_pct: customProtein.trim() ? Number(customProtein.replace(',', '.')) : null,
        fat_pct: customFat.trim() ? Number(customFat.replace(',', '.')) : null,
        moisture_pct: customMoisture.trim() ? Number(customMoisture.replace(',', '.')) : null,
        fiber_pct: customFiber.trim() ? Number(customFiber.replace(',', '.')) : null,
        phosphorus_pct: customPhos.trim() ? Number(customPhos.replace(',', '.')) : null,
        sodium_mg_per_100g: customSodium.trim() ? Number(customSodium.replace(',', '.')) : null,
        ingredients_raw: customIngredients.trim() || null,
        is_complete_balanced: customComplete,
      });
      await onCreated(created);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Error';
      if (msg.startsWith('TOXIC_INGREDIENT_IN_FOOD:')) {
        setCustomError(t('foods.custom.toxicError', { item: msg.split(':')[1] ?? msg }));
      } else {
        setCustomError(msg);
      }
    } finally {
      setSavingCustom(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-end justify-center">
      <form
        onSubmit={handleCreateCustomFood}
        className="w-full max-w-[430px] bg-surface rounded-t-lg p-5 max-h-[88vh] overflow-y-auto flex flex-col gap-3 border-t border-outline"
      >
        <div className="flex items-start justify-between gap-2">
          <div className="flex flex-col">
            <h2 className="font-headline text-[18px] font-semibold text-on-surface">
              {t('foods.custom.title')}
            </h2>
            <p className="text-[12px] text-on-surface-variant">{t('foods.custom.subtitle')}</p>
          </div>
          <button type="button" onClick={onClose} aria-label={t('common.close')}>
            <X className="w-5 h-5 text-on-surface-variant" />
          </button>
        </div>

        <div className="rounded-md bg-surface-variant border border-outline p-3 flex flex-col gap-2">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-[12px] font-bold text-on-surface">
              <Sparkles className="w-3.5 h-3.5 text-primary" aria-hidden="true" />
              <span>{t('foods.custom.labelHelperTitle')}</span>
            </span>
            <label className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-surface border border-outline text-[11px] font-bold text-on-surface cursor-pointer shrink-0 hover:bg-primary-container">
              <Camera className="w-3.5 h-3.5" aria-hidden="true" />
              <span>{t('foods.custom.uploadPhoto')}</span>
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp"
                onChange={(e) => void handleLabelImageChange(e)}
                className="hidden"
              />
            </label>
          </div>
          <p className="text-[11px] text-on-surface-variant">{t('foods.custom.labelHelperHint')}</p>
          <textarea
            rows={3}
            aria-label={t('foods.custom.labelHelperTitle')}
            value={labelRawText}
            onChange={(e) => setLabelRawText(e.target.value)}
            placeholder={t('foods.custom.labelPastePlaceholder')}
            className="rounded border border-outline-variant bg-surface px-2.5 py-2 text-[12px] text-on-surface"
          />
          <button
            type="button"
            disabled={parsingLabel || !labelRawText.trim()}
            onClick={() => void handleParseLabelText()}
            className="self-start px-3.5 py-1.5 rounded-full bg-secondary-container text-on-secondary-container text-[12px] font-bold disabled:opacity-60"
          >
            {parsingLabel ? t('foods.custom.extracting') : t('foods.custom.extractButton')}
          </button>
          {labelPreview && (
            <div className="rounded bg-caution-container text-on-caution-container px-2.5 py-1.5 text-[11px] font-semibold">
              {t('foods.custom.reviewNotice', {
                count: labelPreview.extracted_fields.length,
              })}
              {labelPreview.warnings.includes('MISSING_KCAL_PER_100G')
                ? ` ${t('foods.custom.missingKcal')}`
                : ''}
              {labelPreview.ocr_engine ? ` (${labelPreview.ocr_engine})` : ''}
            </div>
          )}
        </div>

        {customError && (
          <div
            role="alert"
            className="rounded-md bg-critical-container border border-critical p-3 text-[12px] font-semibold text-on-critical-container"
          >
            {customError}
          </div>
        )}

        <label className="flex flex-col gap-1 text-[12px] font-bold text-on-surface-variant">
          {t('foods.custom.name')}
          <input
            type="text"
            required
            minLength={2}
            value={customName}
            onChange={(e) => setCustomName(e.target.value)}
            className="rounded border border-outline-variant bg-surface px-3 py-2 text-[14px] text-on-surface"
          />
        </label>

        <div className="grid grid-cols-2 gap-2">
          <label className="flex flex-col gap-1 text-[12px] font-bold text-on-surface-variant">
            {t('foods.custom.brand')}
            <input
              type="text"
              value={customBrand}
              onChange={(e) => setCustomBrand(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-3 py-2 text-[14px] text-on-surface"
            />
          </label>
          <label className="flex flex-col gap-1 text-[12px] font-bold text-on-surface-variant">
            {t('foods.custom.category')}
            <select
              value={customCategory}
              onChange={(e) => setCustomCategory(e.target.value as FoodCategory)}
              className="rounded border border-outline-variant bg-surface px-3 py-2 text-[14px] text-on-surface"
            >
              {(['dry', 'wet', 'therapeutic', 'natural', 'treat'] as const).map((cat) => (
                <option key={cat} value={cat}>
                  {t(`foods.categories.${cat}`)}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="grid grid-cols-3 gap-2">
          <label className="flex flex-col gap-1 text-[12px] font-bold text-on-surface-variant">
            {t('foods.custom.kcal')}
            <input
              type="number"
              step="0.1"
              min="1"
              required
              value={customKcal}
              onChange={(e) => setCustomKcal(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-2.5 py-2 text-[14px] text-on-surface tabular-nums"
            />
          </label>
          <label className="flex flex-col gap-1 text-[12px] font-bold text-on-surface-variant">
            {t('foods.custom.protein')}
            <input
              type="number"
              step="0.1"
              min="0"
              max="100"
              value={customProtein}
              onChange={(e) => setCustomProtein(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-2.5 py-2 text-[14px] text-on-surface tabular-nums"
            />
          </label>
          <label className="flex flex-col gap-1 text-[12px] font-bold text-on-surface-variant">
            {t('foods.custom.phosphorus')}
            <input
              type="number"
              step="0.01"
              min="0"
              max="10"
              value={customPhos}
              onChange={(e) => setCustomPhos(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-2.5 py-2 text-[14px] text-on-surface tabular-nums"
            />
          </label>
        </div>

        <div className="grid grid-cols-4 gap-2">
          <label className="flex flex-col gap-1 text-[11px] font-bold text-on-surface-variant">
            {t('foods.custom.fat')}
            <input
              type="number"
              step="0.1"
              min="0"
              max="100"
              value={customFat}
              onChange={(e) => setCustomFat(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-2 py-1.5 text-[13px] text-on-surface tabular-nums"
            />
          </label>
          <label className="flex flex-col gap-1 text-[11px] font-bold text-on-surface-variant">
            {t('foods.custom.moisture')}
            <input
              type="number"
              step="0.1"
              min="0"
              max="100"
              value={customMoisture}
              onChange={(e) => setCustomMoisture(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-2 py-1.5 text-[13px] text-on-surface tabular-nums"
            />
          </label>
          <label className="flex flex-col gap-1 text-[11px] font-bold text-on-surface-variant">
            {t('foods.custom.fiber')}
            <input
              type="number"
              step="0.1"
              min="0"
              max="100"
              value={customFiber}
              onChange={(e) => setCustomFiber(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-2 py-1.5 text-[13px] text-on-surface tabular-nums"
            />
          </label>
          <label className="flex flex-col gap-1 text-[11px] font-bold text-on-surface-variant">
            {t('foods.custom.sodium')}
            <input
              type="number"
              step="1"
              min="0"
              value={customSodium}
              onChange={(e) => setCustomSodium(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-2 py-1.5 text-[13px] text-on-surface tabular-nums"
            />
          </label>
        </div>

        <label className="flex flex-col gap-1 text-[12px] font-bold text-on-surface-variant">
          {t('foods.custom.ingredients')}
          <textarea
            rows={2}
            value={customIngredients}
            onChange={(e) => setCustomIngredients(e.target.value)}
            placeholder={t('foods.custom.ingredientsPlaceholder')}
            className="rounded border border-outline-variant bg-surface px-3 py-2 text-[13px] text-on-surface"
          />
        </label>

        <label className="inline-flex items-center gap-2 text-[13px] font-semibold text-on-surface">
          <input
            type="checkbox"
            checked={customComplete}
            onChange={(e) => setCustomComplete(e.target.checked)}
            className="rounded accent-[#E07A5F]"
          />
          <span>{t('foods.custom.complete')}</span>
        </label>

        <button
          type="submit"
          disabled={savingCustom}
          className="w-full py-3 rounded-full bg-primary text-on-primary font-bold text-[14px] disabled:opacity-60"
        >
          {savingCustom ? t('common.loading') : t('foods.custom.submit')}
        </button>
      </form>
    </div>
  );
}
