import { AlertTriangle, ArrowLeft, Printer } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate, useParams } from 'react-router-dom';

import { api } from '../api/client';
import { avatarForCat } from '../context/AppContext';
import type { VetReportResponse } from '../types/api';

function fmt(val: number, lang: string, digits = 1): string {
  return val.toLocaleString(lang === 'en' ? 'en-US' : 'pt-BR', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function VetReportPage() {
  const { catId } = useParams<{ catId: string }>();
  const navigate = useNavigate();
  const { t, i18n } = useTranslation();

  const [report, setReport] = useState<VetReportResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!catId) return;
    void api
      .getVetReport(catId)
      .then((res) => {
        setReport(res);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Report error'));
  }, [catId]);

  if (error) {
    return (
      <section className="flex flex-col gap-3">
        <button
          type="button"
          onClick={() => navigate('/cats')}
          className="no-print inline-flex self-start items-center gap-1.5 px-3 py-1.5 rounded-full bg-surface border border-outline text-[13px] font-bold"
        >
          <ArrowLeft className="w-4 h-4" aria-hidden="true" />
          <span>{t('report.back')}</span>
        </button>
        <div role="alert" className="rounded-md bg-critical-container border border-critical p-4 text-[13px] text-on-critical-container">
          {error}
        </div>
      </section>
    );
  }

  if (!report) {
    return <p className="text-[14px] text-on-surface-variant">{t('common.loading')}</p>;
  }

  const avatar = avatarForCat(report.cat.name, report.cat.avatar_key);
  const currentRev = report.active_plan?.revisions[0] ?? null;

  return (
    <section className="flex flex-col gap-4">
      <div className="no-print flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => navigate('/cats')}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-surface border border-outline text-[13px] font-bold text-on-surface"
        >
          <ArrowLeft className="w-4 h-4" aria-hidden="true" />
          <span>{t('report.back')}</span>
        </button>
        <button
          type="button"
          onClick={() => window.print()}
          className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-full bg-primary text-on-primary text-[13px] font-bold"
        >
          <Printer className="w-4 h-4" aria-hidden="true" />
          <span>{t('report.print')}</span>
        </button>
      </div>

      <article className="bg-surface border border-outline rounded-lg p-5 shadow-card flex flex-col gap-4">
        <div className="flex items-center justify-between gap-3 border-b border-outline pb-3">
          <div className="flex items-center gap-3 min-w-0">
            {avatar && (
              <img
                src={avatar}
                alt={report.cat.name}
                className="w-12 h-12 rounded-full object-cover border border-primary shrink-0"
              />
            )}
            <div className="flex flex-col min-w-0">
              <h1 className="font-headline text-[20px] font-semibold text-on-surface">
                {t('report.title')}
              </h1>
              <span className="text-[12px] text-on-surface-variant">
                {t('report.generatedAt', {
                  date: new Date(report.generated_at).toLocaleString(
                    i18n.language === 'en' ? 'en-US' : 'pt-BR',
                  ),
                })}
              </span>
            </div>
          </div>
        </div>

        {report.has_high_alert && (
          <div role="alert" className="rounded-md bg-critical-container border border-critical p-3 flex items-center gap-2 text-on-critical-container text-[13px] font-semibold">
            <AlertTriangle className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>{t('report.highAlert')}</span>
          </div>
        )}

        <div className="flex flex-col gap-2">
          <h2 className="font-headline text-[15px] font-semibold text-on-surface">
            {t('report.profileSection')}
          </h2>
          <div className="grid grid-cols-2 gap-2 text-[13px] tabular-nums">
            <div className="rounded bg-surface-variant p-2.5">
              <span className="block text-[11px] text-on-surface-variant">{t('cats.name')}</span>
              <strong>{report.cat.name}</strong>
            </div>
            <div className="rounded bg-surface-variant p-2.5">
              <span className="block text-[11px] text-on-surface-variant">{t('cats.weight')}</span>
              <strong>
                {fmt(report.cat.weight_kg, i18n.language)} kg
                {report.cat.ideal_weight_kg
                  ? ` (${t('cats.ideal')}: ${fmt(report.cat.ideal_weight_kg, i18n.language)} kg)`
                  : ''}
              </strong>
            </div>
            <div className="rounded bg-surface-variant p-2.5">
              <span className="block text-[11px] text-on-surface-variant">
                {t('common.lifeStage')} / BCS
              </span>
              <strong>
                {t(`lifeStages.${report.cat.life_stage}`)}
                {report.cat.bcs ? ` • ${report.cat.bcs}/9` : ''}
              </strong>
            </div>
            <div className="rounded bg-surface-variant p-2.5">
              <span className="block text-[11px] text-on-surface-variant">{t('cats.goal')}</span>
              <strong>
                {t(`goals.${report.cat.goal}`)} •{' '}
                {report.cat.neutered ? t('common.neutered') : t('common.intact')}
              </strong>
            </div>
          </div>
          {(report.cat.clinical_conditions.length > 0 || report.cat.restrictions.length > 0) && (
            <p className="text-[12px] text-on-surface-variant">
              {report.cat.clinical_conditions.length > 0 &&
                `Condições: ${report.cat.clinical_conditions.join(', ')}. `}
              {report.cat.restrictions.length > 0 &&
                `Restrições: ${report.cat.restrictions.join(', ')}.`}
            </p>
          )}
        </div>

        <div className="flex flex-col gap-1.5 border-t border-outline pt-3">
          <h2 className="font-headline text-[15px] font-semibold text-on-surface">
            {t('report.energySection')}
          </h2>
          <p className="font-mono text-[13px] tabular-nums text-on-surface">
            RER {fmt(report.energy_estimate.rer_kcal, i18n.language)} kcal x{' '}
            {report.energy_estimate.der_factor.toFixed(1)} ={' '}
            <strong>{fmt(report.energy_estimate.der_kcal, i18n.language)} kcal/dia</strong>
          </p>
          <p className="text-[12px] text-on-surface-variant">
            Basis: {fmt(report.energy_estimate.basis_weight_kg, i18n.language)} kg (
            {report.energy_estimate.basis_weight_source})
          </p>
        </div>

        <div className="flex flex-col gap-2 border-t border-outline pt-3">
          <h2 className="font-headline text-[15px] font-semibold text-on-surface">
            {t('report.planSection')}
          </h2>
          {currentRev ? (
            <div className="rounded-md bg-secondary-container p-3 flex flex-col gap-1.5 text-[13px] tabular-nums">
              <strong>
                {report.active_plan?.name} (v{currentRev.revision_number}) —{' '}
                {fmt(currentRev.target_kcal_per_day, i18n.language)} kcal/dia (
                {currentRev.meals_per_day}x)
              </strong>
              {currentRev.items.map((item) => (
                <span key={item.food_slug}>
                  • {item.food_name}: {fmt(item.grams_per_day, i18n.language)} g/dia (
                  {fmt(item.grams_per_meal, i18n.language)} g/ref) — {Math.round(item.share_kcal_pct)}%
                </span>
              ))}
            </div>
          ) : (
            <p className="text-[13px] text-on-surface-variant">{t('report.noActivePlan')}</p>
          )}
        </div>

        <div className="flex flex-col gap-2 border-t border-outline pt-3">
          <h2 className="font-headline text-[15px] font-semibold text-on-surface">
            {t('report.adherenceSection')}
          </h2>
          <div className="grid grid-cols-3 gap-2 text-center text-[12px] tabular-nums">
            <div className="rounded bg-surface-variant p-2">
              <strong className="block text-[16px] text-on-surface">
                {fmt(report.feeding_adherence_7d.avg_adherence_pct, i18n.language, 0)}%
              </strong>
              <span className="text-on-surface-variant">{t('report.avgAdherence')}</span>
            </div>
            <div className="rounded bg-surface-variant p-2">
              <strong className="block text-[16px] text-on-surface">
                {report.feeding_adherence_7d.total_meals_logged}
              </strong>
              <span className="text-on-surface-variant">{t('report.mealsLogged')}</span>
            </div>
            <div className="rounded bg-surface-variant p-2">
              <strong className="block text-[16px] text-on-surface">
                {report.feeding_adherence_7d.days_with_refusal}
              </strong>
              <span className="text-on-surface-variant">{t('report.refusalDays')}</span>
            </div>
          </div>
        </div>

        <div className="flex flex-col gap-2 border-t border-outline pt-3">
          <div className="flex items-center justify-between">
            <h2 className="font-headline text-[15px] font-semibold text-on-surface">
              {t('report.weightsSection')}
            </h2>
            {report.weight_delta_kg !== null && (
              <span className="text-[12px] font-bold font-mono tabular-nums text-on-secondary-container">
                {t('report.deltaLabel')}: {report.weight_delta_kg > 0 ? '+' : ''}
                {fmt(report.weight_delta_kg, i18n.language, 2)} kg
              </span>
            )}
          </div>
          {report.recent_weights.length === 0 ? (
            <p className="text-[13px] text-on-surface-variant">{t('report.noWeights')}</p>
          ) : (
            <div className="flex flex-col divide-y divide-outline text-[12px] tabular-nums">
              {report.recent_weights.map((rec) => (
                <div key={rec.id} className="py-1.5 flex items-center justify-between gap-2">
                  <span>
                    {new Date(rec.recorded_at).toLocaleDateString(
                      i18n.language === 'en' ? 'en-US' : 'pt-BR',
                    )}
                  </span>
                  <strong>{fmt(rec.weight_kg, i18n.language, 2)} kg</strong>
                  <span className="text-on-surface-variant">
                    {rec.appetite ? t(`checkIn.appetites.${rec.appetite}`, { defaultValue: rec.appetite }) : '—'}
                  </span>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${
                      rec.clinical_alert_level === 'high'
                        ? 'bg-critical-container text-on-critical-container'
                        : rec.clinical_alert_level === 'moderate' ||
                            rec.clinical_alert_level === 'watch'
                          ? 'bg-caution-container text-on-caution-container'
                          : 'bg-safe-container text-on-safe-container'
                    }`}
                  >
                    {t(`cats.alertLevels.${rec.clinical_alert_level}`)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <p className="text-[11px] text-on-surface-variant border-t border-outline pt-3 leading-relaxed">
          {t('report.disclaimer')}
        </p>
      </article>
    </section>
  );
}
