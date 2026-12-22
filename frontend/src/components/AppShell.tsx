import { Cat, MessageCircleHeart, Sparkles, UtensilsCrossed } from 'lucide-react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { NavLink } from 'react-router-dom';

import { avatarForCat, useAppContext } from '../context/AppContext';

interface AppShellProps {
  children: ReactNode;
}

const navItems = [
  { to: '/cats', labelKey: 'nav.cats', icon: Cat },
  { to: '/foods', labelKey: 'nav.foods', icon: UtensilsCrossed },
  { to: '/plans', labelKey: 'nav.plans', icon: Sparkles },
  { to: '/assistant', labelKey: 'nav.assistant', icon: MessageCircleHeart },
] as const;

export function AppShell({ children }: AppShellProps) {
  const { t, i18n } = useTranslation();
  const { activeCat } = useAppContext();
  const isPt = i18n.language === 'pt-BR';
  const avatar = activeCat ? avatarForCat(activeCat.name, activeCat.avatar_key) : null;

  const setLocale = (locale: 'pt-BR' | 'en') => {
    void i18n.changeLanguage(locale);
    document.documentElement.lang = locale;
  };

  return (
    <div className="print-shell min-h-screen max-w-[430px] mx-auto bg-background flex flex-col relative pb-28 sm:border-x sm:border-outline/70 sm:shadow-card">
      <header className="px-4 pt-4 pb-2 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          {avatar ? (
            <img
              src={avatar}
              alt={activeCat?.name ?? ''}
              className="w-8 h-8 rounded-full object-cover border border-primary shrink-0"
            />
          ) : (
            <div className="w-8 h-8 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
              <Cat className="w-[18px] h-[18px]" aria-hidden="true" />
            </div>
          )}
          <span className="font-headline text-[16px] font-semibold text-on-surface truncate">
            {activeCat ? t('greeting', { name: activeCat.name }) : t('greetingDefault')}
          </span>
        </div>

        <div
          role="group"
          aria-label="Language"
          className="inline-flex items-center bg-surface border border-outline rounded-full p-0.5 shrink-0"
        >
          <button
            type="button"
            aria-pressed={isPt}
            onClick={() => setLocale('pt-BR')}
            className={`px-2 py-0.5 rounded-full text-[12px] font-bold transition-colors ${
              isPt ? 'bg-primary-container text-on-primary-container' : 'text-on-surface-variant'
            }`}
          >
            PT
          </button>
          <button
            type="button"
            aria-pressed={!isPt}
            onClick={() => setLocale('en')}
            className={`px-2 py-0.5 rounded-full text-[12px] font-bold transition-colors ${
              !isPt ? 'bg-primary-container text-on-primary-container' : 'text-on-surface-variant'
            }`}
          >
            EN
          </button>
        </div>
      </header>

      <main className="px-4 flex flex-col gap-4 pt-2 flex-1">{children}</main>

      <nav
        aria-label="Main navigation"
        className="fixed bottom-4 left-1/2 -translate-x-1/2 w-[calc(100%-32px)] max-w-[398px] bg-surface border border-outline rounded-full px-2 py-1.5 shadow-nav flex items-center justify-between z-30"
      >
        {navItems.map(({ to, labelKey, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              `flex-1 flex flex-col items-center gap-0.5 py-1.5 rounded-full transition-colors ${
                isActive
                  ? 'bg-primary-container text-on-primary-container'
                  : 'text-on-surface-variant hover:text-on-surface'
              }`
            }
          >
            <Icon className="w-5 h-5" aria-hidden="true" />
            <span className="text-[12px] font-semibold leading-tight">{t(labelKey)}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
