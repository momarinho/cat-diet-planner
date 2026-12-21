import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';

import { api } from '../api/client';
import type { Cat, DraftPlanSuggestion, FoodItem } from '../types/api';

interface AppContextValue {
  cats: Cat[];
  activeCat: Cat | null;
  setActiveCatId: (id: string) => void;
  refreshCats: (selectId?: string) => Promise<void>;
  foods: FoodItem[];
  loadingCats: boolean;
  apiError: string | null;
  draftPlan: DraftPlanSuggestion | null;
  setDraftPlan: (draft: DraftPlanSuggestion | null) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [cats, setCats] = useState<Cat[]>([]);
  const [activeCatId, setActiveCatId] = useState<string | null>(null);
  const [foods, setFoods] = useState<FoodItem[]>([]);
  const [loadingCats, setLoadingCats] = useState(true);
  const [apiError, setApiError] = useState<string | null>(null);
  const [draftPlan, setDraftPlan] = useState<DraftPlanSuggestion | null>(null);

  const refreshCats = useCallback(async (selectId?: string) => {
    try {
      const res = await api.listCats();
      setCats(res.items);
      setApiError(null);
      if (selectId) {
        setActiveCatId(selectId);
      } else if (res.items.length > 0) {
        setActiveCatId((prev) =>
          prev && res.items.some((cat) => cat.id === prev) ? prev : res.items[0].id,
        );
      } else {
        setActiveCatId(null);
      }
    } catch (err) {
      setApiError(err instanceof Error ? err.message : 'API error');
    } finally {
      setLoadingCats(false);
    }
  }, []);

  useEffect(() => {
    void refreshCats();
    void api
      .listFoods()
      .then((res) => setFoods(res.items))
      .catch(() => {
        // Handled per page if offline
      });
  }, [refreshCats]);

  const activeCat = cats.find((cat) => cat.id === activeCatId) ?? null;

  return (
    <AppContext.Provider
      value={{
        cats,
        activeCat,
        setActiveCatId,
        refreshCats,
        foods,
        loadingCats,
        apiError,
        draftPlan,
        setDraftPlan,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useAppContext(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useAppContext must be used inside AppProvider');
  return ctx;
}

export const CAT_AVATARS = [
  { key: 'orange_tabby', src: '/assets/cat-milo.webp' },
  { key: 'gray_tuxedo', src: '/assets/cat-luna.webp' },
  { key: 'brown_tabby', src: '/assets/cat-brown-tabby.webp' },
  { key: 'white', src: '/assets/cat-white.webp' },
  { key: 'black', src: '/assets/cat-black.webp' },
  { key: 'tortie', src: '/assets/cat-tortie.webp' },
  { key: 'calico', src: '/assets/cat-calico.webp' },
  { key: 'siamese', src: '/assets/cat-siamese.webp' },
] as const;

export type CatAvatarKey = (typeof CAT_AVATARS)[number]['key'];

export function avatarForCat(name: string, avatarKey?: string | null): string | null {
  if (avatarKey) {
    const found = CAT_AVATARS.find((item) => item.key === avatarKey);
    if (found) return found.src;
  }
  const lower = name.trim().toLowerCase();
  if (lower.includes('milo')) return '/assets/cat-milo.webp';
  if (lower.includes('luna')) return '/assets/cat-luna.webp';
  return null;
}
