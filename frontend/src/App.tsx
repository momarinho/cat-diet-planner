import { useTranslation } from 'react-i18next';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';

import { AppShell } from './components/AppShell';

type PageKey = 'cats' | 'foods' | 'plans' | 'assistant';

function PlaceholderPage({ pageKey }: { pageKey: PageKey }) {
  const { t } = useTranslation();

  return (
    <section className="flex flex-col gap-4">
      <div className="flex items-center justify-between gap-2">
        <h1 className="font-headline text-[22px] font-semibold text-on-surface">
          {t(`pages.${pageKey}.title`)}
        </h1>
        <span className="px-2.5 py-0.5 rounded-full bg-safe-container text-on-safe-container text-[12px] font-bold">
          {t('sprint0.badge')}
        </span>
      </div>

      <article className="bg-surface border border-outline rounded-lg p-5 shadow-card flex flex-col gap-3">
        <p className="text-[15px] leading-relaxed text-on-surface">
          {t(`pages.${pageKey}.description`)}
        </p>
        <p className="text-[13px] text-on-surface-variant pt-2 border-t border-outline">
          {t('disclaimer')}
        </p>
      </article>
    </section>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AppShell>
        <Routes>
          <Route path="/" element={<Navigate to="/cats" replace />} />
          <Route path="/cats" element={<PlaceholderPage pageKey="cats" />} />
          <Route path="/foods" element={<PlaceholderPage pageKey="foods" />} />
          <Route path="/plans" element={<PlaceholderPage pageKey="plans" />} />
          <Route path="/assistant" element={<PlaceholderPage pageKey="assistant" />} />
        </Routes>
      </AppShell>
    </BrowserRouter>
  );
}

export default App;
