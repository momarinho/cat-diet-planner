import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react';

import { api } from '../api/client';
import { Toast, type ToastMessage, type ToastTone } from '../components/Toast';
import type {
  AssistantChatResponse,
  Cat,
  DraftPlanSuggestion,
  FoodItem,
} from '../types/api';

export interface ChatTurn {
  id: string;
  userMessage: string;
  response: AssistantChatResponse;
}

export interface SelectedFoodForPlan {
  slug: string;
  category: FoodItem['category'];
  kcalPer100g: number;
}

interface AppContextValue {
  cats: Cat[];
  activeCat: Cat | null;
  setActiveCatId: (id: string) => void;
  refreshCats: (selectId?: string) => Promise<void>;
  refreshFoods: () => Promise<void>;
  foods: FoodItem[];
  loadingCats: boolean;
  apiError: string | null;
  draftPlan: DraftPlanSuggestion | null;
  setDraftPlan: (draft: DraftPlanSuggestion | null) => void;
  selectedFoodForPlan: SelectedFoodForPlan | null;
  setSelectedFoodForPlan: (food: SelectedFoodForPlan | null) => void;
  getChatTurns: (catKey: string) => ChatTurn[];
  appendChatTurn: (catKey: string, turn: ChatTurn) => void;
  clearChatTurns: (catKey: string) => void;
  getConversationId: (catKey: string) => string | null;
  setConversationId: (catKey: string, conversationId: string) => void;
  showToast: (text: string, tone?: ToastTone) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [cats, setCats] = useState<Cat[]>([]);
  const [activeCatId, setActiveCatId] = useState<string | null>(null);
  const [foods, setFoods] = useState<FoodItem[]>([]);
  const [loadingCats, setLoadingCats] = useState(true);
  const [apiError, setApiError] = useState<string | null>(null);
  const [draftPlan, setDraftPlan] = useState<DraftPlanSuggestion | null>(null);
  const [selectedFoodForPlan, setSelectedFoodForPlan] = useState<SelectedFoodForPlan | null>(null);
  const [chatTurnsByCat, setChatTurnsByCat] = useState<Record<string, ChatTurn[]>>({});
  const [conversationIdByCat, setConversationIdByCat] = useState<Record<string, string>>({});
  const [toast, setToast] = useState<ToastMessage | null>(null);
  const toastTimerRef = useRef<number | null>(null);

  const showToast = useCallback((text: string, tone: ToastTone = 'safe') => {
    if (toastTimerRef.current !== null) {
      window.clearTimeout(toastTimerRef.current);
    }
    setToast({ id: Date.now(), text, tone });
    toastTimerRef.current = window.setTimeout(() => {
      setToast(null);
      toastTimerRef.current = null;
    }, 2800);
  }, []);

  useEffect(() => {
    return () => {
      if (toastTimerRef.current !== null) {
        window.clearTimeout(toastTimerRef.current);
      }
    };
  }, []);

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

  const refreshFoods = useCallback(async () => {
    try {
      const res = await api.listFoods();
      setFoods(res.items);
    } catch {
      // Handled per page if offline
    }
  }, []);

  useEffect(() => {
    void refreshCats();
    void refreshFoods();
  }, [refreshCats, refreshFoods]);

  const getChatTurns = useCallback(
    (catKey: string) => chatTurnsByCat[catKey] ?? [],
    [chatTurnsByCat],
  );

  const appendChatTurn = useCallback((catKey: string, turn: ChatTurn) => {
    setChatTurnsByCat((prev) => ({
      ...prev,
      [catKey]: [...(prev[catKey] ?? []), turn],
    }));
  }, []);

  const getConversationId = useCallback(
    (catKey: string) => conversationIdByCat[catKey] ?? null,
    [conversationIdByCat],
  );

  const setConversationId = useCallback((catKey: string, conversationId: string) => {
    setConversationIdByCat((prev) => ({
      ...prev,
      [catKey]: conversationId,
    }));
  }, []);

  const clearChatTurns = useCallback((catKey: string) => {
    setChatTurnsByCat((prev) => {
      const next = { ...prev };
      delete next[catKey];
      return next;
    });
    setConversationIdByCat((prev) => {
      const next = { ...prev };
      delete next[catKey];
      return next;
    });
  }, []);

  const activeCat = cats.find((cat) => cat.id === activeCatId) ?? null;

  return (
    <AppContext.Provider
      value={{
        cats,
        activeCat,
        setActiveCatId,
        refreshCats,
        refreshFoods,
        foods,
        loadingCats,
        apiError,
        draftPlan,
        setDraftPlan,
        selectedFoodForPlan,
        setSelectedFoodForPlan,
        getChatTurns,
        appendChatTurn,
        clearChatTurns,
        getConversationId,
        setConversationId,
        showToast,
      }}
    >
      {children}
      <Toast toast={toast} />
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
