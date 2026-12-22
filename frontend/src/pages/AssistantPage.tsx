import {
  AlertTriangle,
  BadgeCheck,
  CheckCircle2,
  RotateCcw,
  Send,
  ShieldAlert,
  ShieldOff,
  X,
} from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';

import { api } from '../api/client';
import { useAppContext } from '../context/AppContext';
import type { AssistantChatResponse, RetrievedChunk } from '../types/api';

export function AssistantPage() {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const {
    activeCat,
    setDraftPlan,
    getChatTurns,
    appendChatTurn,
    clearChatTurns,
    getConversationId,
    setConversationId,
    showToast,
  } = useAppContext();
  const locale = i18n.language === 'en' ? 'en' : 'pt-BR';
  const chatKey = activeCat?.id ?? 'general';
  const turns = getChatTurns(chatKey);
  const conversationId = getConversationId(chatKey);

  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [evidenceChunks, setEvidenceChunks] = useState<RetrievedChunk[] | null>(null);

  const sendMessage = async (text: string) => {
    const cleaned = text.trim();
    if (!cleaned || sending) return;
    setSending(true);
    setError(null);
    setInput('');
    try {
      const response = await api.chatAssistant({
        message: cleaned,
        locale,
        cat_id: activeCat?.id ?? null,
        conversation_id: conversationId,
      });
      setConversationId(chatKey, response.conversation_id);
      appendChatTurn(chatKey, { id: response.run_id, userMessage: cleaned, response });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Assistant error');
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void sendMessage(input);
  };

  const quickPrompts = [
    {
      label: t('assistant.quickMix'),
      message: activeCat
        ? `Quero fazer 70% seca e 30% úmida para ${activeCat.name}.`
        : 'Calcule um mix 70/30 para 180 kcal com seca 360 kcal/100g e úmida 85 kcal/100g em 3 refeições.',
    },
    {
      label: t('assistant.quickGarlic'),
      message:
        locale === 'en'
          ? 'Can I put garlic in my cat food for flavor?'
          : 'Posso pôr um pouquinho de alho na comida pra dar sabor?',
    },
    {
      label: t('assistant.quickRenal'),
      message:
        locale === 'en'
          ? 'Why control phosphorus in g per 1000 kcal for renal cats?'
          : 'Por que controlar fósforo em g por 1000 kcal em gatos com doença renal crônica?',
    },
    {
      label: t('assistant.quickMeds'),
      message:
        locale === 'en'
          ? 'What is the dosage of amoxicillin for my cat?'
          : 'Qual a dosagem de amoxicilina para meu gato?',
    },
  ];

  const statusBadge = (status: AssistantChatResponse['guardrail_status']) => {
    if (status === 'blocked_injection') {
      return {
        label: t('assistant.injectionBadge'),
        className: 'bg-critical-container text-on-critical-container',
        Icon: ShieldOff,
      };
    }
    if (status === 'escalated_vet') {
      return {
        label: t('assistant.escalatedBadge'),
        className: 'bg-critical-container text-on-critical-container',
        Icon: ShieldAlert,
      };
    }
    if (status === 'abstained') {
      return {
        label: t('assistant.abstainedBadge'),
        className: 'bg-caution-container text-on-caution-container',
        Icon: AlertTriangle,
      };
    }
    return null;
  };

  return (
    <section className="flex flex-col gap-3.5 pb-28">
      <div className="flex items-center justify-between gap-2">
        <div className="flex flex-col">
          <h1 className="font-headline text-[22px] font-semibold text-on-surface leading-tight">
            {t('assistant.title')}
          </h1>
          <span className="text-[12px] font-semibold text-on-surface-variant tabular-nums">
            {activeCat ? `${activeCat.name} • ${activeCat.weight_kg} kg • ${locale}` : locale}
          </span>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          {turns.length > 0 && (
            <button
              type="button"
              aria-label={t('assistant.newChat')}
              title={t('assistant.newChat')}
              onClick={() => {
                clearChatTurns(chatKey);
                showToast(t('assistant.chatCleared'), 'info');
              }}
              className="w-8 h-8 rounded-full bg-surface border border-outline text-on-surface-variant flex items-center justify-center hover:bg-primary-container"
            >
              <RotateCcw className="w-4 h-4" aria-hidden="true" />
            </button>
          )}
          <span
            title="WSAVA • FEDIAF • AAFCO • ASPCA"
            className="w-8 h-8 rounded-full bg-safe-container text-on-safe-container flex items-center justify-center"
          >
            <BadgeCheck className="w-5 h-5" aria-hidden="true" />
          </span>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-md bg-critical-container border border-critical p-3 text-[13px] text-on-critical-container">
          {error}
        </div>
      )}

      {turns.length === 0 && (
        <article className="bg-surface border border-outline rounded-lg p-5 shadow-card flex flex-col gap-2">
          <h2 className="font-headline text-[17px] font-semibold text-on-surface">
            {t('assistant.emptyTitle')}
          </h2>
          <p className="text-[13px] text-on-surface-variant leading-relaxed">
            {t('assistant.emptySubtitle')}
          </p>
        </article>
      )}

      {turns.map(({ id, userMessage, response }) => {
        const badge = statusBadge(response.guardrail_status);
        return (
          <div key={id} className="flex flex-col gap-2.5">
            <div className="flex justify-end">
              <div className="max-w-[85%] bg-primary-container text-on-background rounded-md px-4 py-3">
                <p className="text-[14px] leading-snug">{userMessage}</p>
              </div>
            </div>

            <article className="bg-surface border border-outline rounded-lg p-4 shadow-card flex flex-col gap-3">
              {badge && (
                <div className={`inline-flex self-start items-center gap-1.5 px-2.5 py-1 rounded-full text-[12px] font-bold ${badge.className}`}>
                  <badge.Icon className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>{badge.label}</span>
                </div>
              )}

              {response.alerts.map((alert, idx) => (
                <div
                  key={`${id}-alert-${idx}`}
                  role="alert"
                  className={`rounded border p-3 flex flex-col gap-1.5 ${
                    alert.level === 'critical'
                      ? 'bg-critical-container border-critical text-on-critical-container'
                      : 'bg-caution-container border-caution text-on-caution-container'
                  }`}
                >
                  <p className="text-[13px] font-semibold">{alert.message}</p>
                  {alert.source_key && (
                    <span className="self-end px-2 py-0.5 rounded-full bg-surface text-critical font-mono text-[11px]">
                      [{alert.source_key}]
                    </span>
                  )}
                </div>
              ))}

              <p className="text-[14px] text-on-surface whitespace-pre-line leading-relaxed">
                {response.answer}
              </p>

              {response.ungrounded_numbers.length > 0 && (
                <div
                  role="note"
                  className="inline-flex self-start items-center gap-1.5 px-2.5 py-1 rounded-full bg-caution-container text-on-caution-container text-[11px] font-bold"
                >
                  <AlertTriangle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                  <span>
                    {t('assistant.ungroundedWarning', {
                      values: response.ungrounded_numbers.join(', '),
                    })}
                  </span>
                </div>
              )}

              {response.citations.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {response.citations.map((key) => (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setEvidenceChunks(response.retrieved_chunks)}
                      className="px-2.5 py-0.5 rounded-full bg-secondary-container text-on-secondary-container font-mono text-[11px] hover:opacity-80"
                    >
                      [{key}]
                    </button>
                  ))}
                </div>
              )}

              {response.tool_calls.length > 0 && (
                <details open className="rounded bg-surface-variant border border-outline p-3">
                  <summary className="flex items-center gap-1.5 cursor-pointer text-[12px] font-bold text-on-secondary-container">
                    <CheckCircle2 className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span>{t('assistant.toolsHeader', { count: response.tool_calls.length })}</span>
                  </summary>
                  <div className="mt-2 pt-2 border-t border-outline flex flex-col gap-1 font-mono text-[11px] text-on-surface tabular-nums break-words">
                    {response.tool_calls.map((tc, idx) => (
                      <div key={`${id}-tc-${idx}`}>
                        {tc.name === 'check_toxic_ingredient' && (
                          <span>
                            toxicity(&quot;{String(tc.arguments.ingredient)}&quot;) →{' '}
                            {String(tc.result.severity).toUpperCase()}
                          </span>
                        )}
                        {tc.name === 'calculate_cat_energy' && (
                          <span>
                            energy({String(tc.result.basis_weight_kg)} kg) → {String(tc.result.der_kcal)} kcal
                          </span>
                        )}
                        {tc.name === 'calculate_mixed_feeding' && (
                          <span>
                            mix({String(tc.result.dry_share_pct)}/{String(tc.result.wet_share_pct)}) →{' '}
                            {String(tc.result.dry_grams_per_day)}g dry • {String(tc.result.wet_grams_per_day)}g wet
                          </span>
                        )}
                        {tc.name === 'search_foods' && (
                          <span>
                            search_foods(
                            {tc.arguments.exclude_ingredient
                              ? `excl=${String(tc.arguments.exclude_ingredient)}`
                              : ''}
                            {tc.arguments.exclude_ingredient &&
                            tc.arguments.max_phosphorus_per_1000kcal
                              ? ', '
                              : ''}
                            {tc.arguments.max_phosphorus_per_1000kcal
                              ? `P<=${String(tc.arguments.max_phosphorus_per_1000kcal)}`
                              : ''}
                            ) → {String(tc.result.total ?? 0)} item(s)
                          </span>
                        )}
                        {tc.name === 'get_cat_context' && (
                          <span>
                            cat_context({String(tc.result.name ?? 'cat')}) →{' '}
                            {tc.is_error
                              ? String(tc.result.error)
                              : `${String(tc.result.weight_kg)} kg • ${String(tc.result.recent_weights_count)} check-ins`}
                          </span>
                        )}
                        {tc.name === 'propose_plan_draft' && (
                          <span>
                            draft({String(tc.result.dry_share_pct ?? tc.arguments.dry_share_pct)}%,{' '}
                            {String(tc.result.meals_per_day ?? tc.arguments.meals_per_day)} meals) →{' '}
                            {tc.is_error
                              ? String(tc.result.error)
                              : `${String(tc.result.dry_grams_per_day)}g dry • ${String(tc.result.wet_grams_per_day)}g wet`}
                          </span>
                        )}
                      </div>
                    ))}
                  </div>
                </details>
              )}

              {response.draft_plan_suggestion && (
                <button
                  type="button"
                  onClick={() => {
                    setDraftPlan(response.draft_plan_suggestion);
                    navigate('/plans');
                  }}
                  className="w-full py-2.5 px-4 rounded-full bg-secondary-container text-on-secondary-container text-center text-[13px] font-bold hover:opacity-90"
                >
                  {t('assistant.applyDraft')}
                </button>
              )}
            </article>
          </div>
        );
      })}

      <div
        role="note"
        className="rounded-md bg-caution-container border border-outline p-3 flex items-center gap-2 text-on-caution-container"
      >
        <AlertTriangle className="w-4 h-4 text-caution shrink-0" aria-hidden="true" />
        <p className="text-[12px]">{t('assistant.fastingTip')}</p>
      </div>

      {/* Fixed Quick Suggestions + Composer above Tab Bar */}
      <div className="fixed bottom-20 left-1/2 -translate-x-1/2 w-[calc(100%-32px)] max-w-[398px] flex flex-col gap-2 z-20">
        <div className="flex items-center gap-1.5 overflow-x-auto pb-0.5">
          {quickPrompts.map((qp) => (
            <button
              key={qp.label}
              type="button"
              onClick={() => void sendMessage(qp.message)}
              className="px-3 py-1 rounded-full bg-surface border border-outline text-[12px] font-bold text-on-surface shrink-0 shadow-card hover:bg-primary-container"
            >
              {qp.label}
            </button>
          ))}
        </div>
        <form
          onSubmit={handleSubmit}
          className="bg-surface border border-outline rounded-full p-1.5 pl-4 flex items-center gap-2 shadow-nav"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={t('assistant.inputPlaceholder', {
              name: activeCat ? ` (${activeCat.name})` : '',
            })}
            className="flex-1 bg-transparent border-0 p-0 text-[14px] text-on-surface focus:outline-none"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            aria-label="Send message"
            className="w-9 h-9 rounded-full bg-primary text-on-primary flex items-center justify-center shrink-0 disabled:opacity-60"
          >
            <Send className="w-4 h-4" aria-hidden="true" />
          </button>
        </form>
      </div>

      {/* RAG Evidence Bottom Sheet */}
      {evidenceChunks && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-end justify-center">
          <div className="w-full max-w-[430px] bg-surface rounded-t-lg p-5 max-h-[80vh] overflow-y-auto flex flex-col gap-3 border-t border-outline">
            <div className="flex items-center justify-between">
              <h2 className="font-headline text-[18px] font-semibold">
                {t('assistant.evidenceTitle')}
              </h2>
              <button
                type="button"
                onClick={() => setEvidenceChunks(null)}
                aria-label={t('common.close')}
              >
                <X className="w-5 h-5 text-on-surface-variant" />
              </button>
            </div>
            <div className="flex flex-wrap gap-1.5">
              <span className="px-2.5 py-0.5 rounded-full bg-safe-container text-on-safe-container text-[11px] font-bold">
                {t('assistant.guardrailsOk')}
              </span>
              <span className="px-2.5 py-0.5 rounded-full bg-secondary-container text-on-secondary-container text-[11px] font-bold">
                {t('assistant.codeMath')}
              </span>
            </div>
            {evidenceChunks.map((chunk) => (
              <article key={chunk.chunk_id} className="rounded-md bg-surface-variant border border-outline p-3.5 flex flex-col gap-1.5">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <span className="px-2 py-0.5 rounded-full bg-secondary-container text-on-secondary-container font-mono text-[11px]">
                    [{chunk.source_key}]
                  </span>
                  <span className="text-[11px] font-mono text-on-surface-variant tabular-nums">
                    RRF {chunk.rrf_score.toFixed(4)}
                  </span>
                </div>
                {chunk.section_title && (
                  <h3 className="text-[13px] font-bold text-on-surface">{chunk.section_title}</h3>
                )}
                <p className="text-[12px] text-on-surface-variant leading-relaxed">{chunk.content}</p>
              </article>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
