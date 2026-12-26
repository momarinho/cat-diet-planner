import { X } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { CAT_AVATARS, type CatAvatarKey } from '../../context/AppContext';
import type { Cat } from '../../types/api';

interface AvatarPickerModalProps {
  cat: Cat;
  saving: boolean;
  onSelect: (key: CatAvatarKey) => void;
  onClose: () => void;
}

export function AvatarPickerModal({ cat, saving, onSelect, onClose }: AvatarPickerModalProps) {
  const { t } = useTranslation();

  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-end justify-center">
      <div className="w-full max-w-[430px] bg-surface rounded-t-lg p-5 flex flex-col gap-3.5 border-t border-outline">
        <div className="flex items-center justify-between">
          <h2 className="font-headline text-[18px] font-semibold">
            {t('cats.changeAvatar')} — {cat.name}
          </h2>
          <button type="button" onClick={onClose} aria-label={t('common.close')}>
            <X className="w-5 h-5 text-on-surface-variant" />
          </button>
        </div>
        <div className="grid grid-cols-4 gap-2.5">
          {CAT_AVATARS.map((item) => {
            const selected = cat.avatar_key === item.key;
            return (
              <button
                key={item.key}
                type="button"
                disabled={saving}
                aria-pressed={selected}
                onClick={() => onSelect(item.key)}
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
  );
}

export function BcsGuideModal({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation();

  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-end justify-center">
      <div className="w-full max-w-[430px] bg-surface rounded-t-lg p-5 flex flex-col gap-3 border-t border-outline">
        <div className="flex items-center justify-between">
          <h2 className="font-headline text-[18px] font-semibold">{t('cats.bcsGuideTitle')}</h2>
          <button type="button" onClick={onClose} aria-label={t('common.close')}>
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
  );
}
