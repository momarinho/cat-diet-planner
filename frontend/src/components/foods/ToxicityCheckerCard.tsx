import type { TFunction } from 'i18next';
import { ShieldCheck } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '../../api/client';
import type { ToxicityCheckResponse } from '../../types/api';

const QUICK_TESTS = ['cebola em pó', 'Alho', 'Uva', 'Lírio', 'Chocolate', 'Xilitol'];

export function getToxicitySeverityStyle(sev: string, t: TFunction) {
  if (sev === 'blocked_critical') {
    return {
      label: t('foods.blockedCritical'),
      box: 'bg-critical-container border-critical text-on-critical-container',
      pill: 'bg-critical text-white',
    };
  }
  if (sev === 'blocked_high') {
    return {
      label: t('foods.blockedHigh'),
      box: 'bg-critical-container border-critical text-on-critical-container',
      pill: 'bg-critical text-white',
    };
  }
  if (sev === 'caution') {
    return {
      label: t('foods.caution'),
      box: 'bg-caution-container border-caution text-on-caution-container',
      pill: 'bg-caution text-white',
    };
  }
  return {
    label: t('foods.notListed'),
    box: 'bg-surface border-outline text-on-surface',
    pill: 'bg-surface-variant text-on-surface-variant',
  };
}

export function ToxicityCheckerCard({ locale }: { locale: 'pt-BR' | 'en' }) {
  const { t } = useTranslation();
  const [checkQuery, setCheckQuery] = useState('cebola em pó');
  const [checkResult, setCheckResult] = useState<ToxicityCheckResponse | null>(null);

  useEffect(() => {
    const trimmed = checkQuery.trim();
    if (!trimmed) {
      setCheckResult(null);
      return;
    }
    const timer = window.setTimeout(() => {
      void api
        .checkToxicity(trimmed)
        .then(setCheckResult)
        .catch(() => setCheckResult(null));
    }, 180);
    return () => window.clearTimeout(timer);
  }, [checkQuery]);

  return (
    <section className="bg-surface-variant border border-outline rounded-lg p-4 flex flex-col gap-3">
      <div className="flex items-center gap-2.5">
        <div className="w-9 h-9 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
          <ShieldCheck className="w-5 h-5" aria-hidden="true" />
        </div>
        <h2 className="font-headline text-[16px] font-semibold text-on-surface">
          {t('foods.checkerTitle')}
        </h2>
      </div>

      <input
        type="text"
        value={checkQuery}
        onChange={(e) => setCheckQuery(e.target.value)}
        placeholder={t('foods.checkerPlaceholder')}
        className="w-full px-3.5 py-2 rounded bg-surface border border-outline-variant text-[15px] text-on-surface focus:outline-none focus:border-primary"
      />

      {checkResult &&
        (() => {
          const style = getToxicitySeverityStyle(checkResult.severity, t);
          const effect =
            checkResult.clinical_effects?.[locale] ?? checkResult.clinical_effects?.['pt-BR'];
          const action =
            checkResult.recommended_action?.[locale] ?? checkResult.recommended_action?.['pt-BR'];
          return (
            <div role="alert" className={`rounded border p-3.5 flex flex-col gap-2 ${style.box}`}>
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${style.pill}`}>
                  {style.label}
                </span>
                {checkResult.source_name && (
                  <span className="px-2 py-0.5 rounded-full bg-surface text-on-surface-variant text-[11px] font-semibold">
                    {checkResult.source_name}
                  </span>
                )}
              </div>
              <span className="font-headline text-[16px] font-semibold">
                {checkResult.matched_term
                  ? `${checkResult.matched_term} (${checkResult.canonical_name})`
                  : checkResult.query}
              </span>
              <p className="text-[13px]">{effect || t('foods.notListedNote')}</p>
              {action && <p className="text-[12px] font-bold">{action}</p>}
            </div>
          );
        })()}

      <div className="flex items-center gap-2 overflow-x-auto pb-0.5">
        {QUICK_TESTS.map((term) => (
          <button
            key={term}
            type="button"
            onClick={() => setCheckQuery(term)}
            className="px-3 py-1 rounded-full bg-surface border border-outline text-[12px] font-semibold text-on-surface shrink-0 hover:bg-primary-container"
          >
            {term}
          </button>
        ))}
      </div>
    </section>
  );
}
