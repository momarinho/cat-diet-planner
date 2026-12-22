import type {
  AssistantChatResponse,
  Cat,
  CatCreateInput,
  DietPlan,
  FeedingLogCreateInput,
  FeedingLogItem,
  FeedingLogListResponse,
  FoodCreateInput,
  FoodItem,
  LabelParseResponse,
  Locale,
  PlanPreviewResponse,
  ToxicityCheckResponse,
  ToxicIngredientItem,
  TransitionScheduleResponse,
  VetReportResponse,
  WeightRecord,
  WeightRecordCreateInput,
} from '../types/api';

const BASE_URL = (
  (import.meta.env.VITE_API_BASE_URL as string | undefined) || 'http://localhost:8000/api/v1'
).replace(/\/$/, '');

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE_URL}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // Keep fallback status message
    }
    throw new Error(detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  listCats: () => request<{ items: Cat[]; total: number }>('/cats'),
  createCat: (payload: CatCreateInput) =>
    request<Cat>('/cats', { method: 'POST', body: JSON.stringify(payload) }),
  updateCat: (catId: string, payload: Partial<CatCreateInput>) =>
    request<Cat>(`/cats/${catId}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteCat: (catId: string) =>
    request<void>(`/cats/${catId}`, { method: 'DELETE' }),
  listWeights: (catId: string) =>
    request<{ items: WeightRecord[]; total: number }>(`/cats/${catId}/weights`),
  createWeight: (catId: string, payload: WeightRecordCreateInput) =>
    request<WeightRecord>(`/cats/${catId}/weights`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listFoods: (params?: {
    q?: string;
    category?: string;
    complete_only?: boolean;
    max_phosphorus_per_1000kcal?: number;
  }) => {
    const query = new URLSearchParams();
    if (params?.q) query.set('q', params.q);
    if (params?.category) query.set('category', params.category);
    if (params?.complete_only) query.set('complete_only', 'true');
    if (params?.max_phosphorus_per_1000kcal) {
      query.set('max_phosphorus_per_1000kcal', String(params.max_phosphorus_per_1000kcal));
    }
    const qs = query.toString();
    return request<{ items: FoodItem[]; total: number }>(`/foods${qs ? `?${qs}` : ''}`);
  },
  listToxicIngredients: (q?: string) => {
    const qs = q ? `?q=${encodeURIComponent(q)}` : '';
    return request<{ items: ToxicIngredientItem[]; total: number }>(`/toxic-ingredients${qs}`);
  },
  createFood: (payload: FoodCreateInput) =>
    request<FoodItem>('/foods', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  parseFoodLabel: (payload: { raw_text?: string; image_base64?: string }) =>
    request<LabelParseResponse>('/foods/parse-label', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  checkToxicity: (ingredient: string) =>
    request<ToxicityCheckResponse>('/calculator/toxicity', {
      method: 'POST',
      body: JSON.stringify({ ingredient }),
    }),

  previewPlan: (payload: {
    cat_id: string;
    dry_food_slug: string;
    wet_food_slug: string;
    dry_share_pct: number;
    meals_per_day?: number;
  }) =>
    request<PlanPreviewResponse>('/plans/preview', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  listCatPlans: (catId: string) =>
    request<{ items: DietPlan[]; total: number }>(`/cats/${catId}/plans`),
  createPlan: (
    catId: string,
    payload: {
      name: string;
      dry_food_slug: string;
      wet_food_slug: string;
      dry_share_pct: number;
      meals_per_day?: number;
      change_reason: string;
      actor_type?: 'user' | 'assistant';
      activate?: boolean;
    },
  ) =>
    request<DietPlan>(`/cats/${catId}/plans`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  addRevision: (
    planId: string,
    payload: {
      dry_food_slug: string;
      wet_food_slug: string;
      dry_share_pct: number;
      meals_per_day?: number;
      change_reason: string;
      actor_type?: 'user' | 'assistant';
    },
  ) =>
    request<DietPlan>(`/plans/${planId}/revisions`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  rollbackPlan: (planId: string, targetRevisionId: string) =>
    request<DietPlan>(`/plans/${planId}/rollback`, {
      method: 'POST',
      body: JSON.stringify({ target_revision_id: targetRevisionId }),
    }),
  activatePlan: (planId: string) =>
    request<DietPlan>(`/plans/${planId}/activate`, { method: 'POST' }),

  listFeedingLogs: (catId: string, targetDate?: string) => {
    const qs = targetDate ? `?date=${encodeURIComponent(targetDate)}` : '';
    return request<FeedingLogListResponse>(`/cats/${catId}/feeding-logs${qs}`);
  },
  createFeedingLog: (catId: string, payload: FeedingLogCreateInput) =>
    request<FeedingLogItem>(`/cats/${catId}/feeding-logs`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  deleteFeedingLog: (catId: string, logId: string) =>
    request<void>(`/cats/${catId}/feeding-logs/${logId}`, { method: 'DELETE' }),
  getTransitionSchedule: (payload: {
    target_kcal_per_day: number;
    old_food_slug: string;
    new_food_slug: string;
    days: number;
    meals_per_day: number;
  }) =>
    request<TransitionScheduleResponse>('/plans/transition-schedule', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getVetReport: (catId: string) => request<VetReportResponse>(`/cats/${catId}/vet-report`),

  chatAssistant: (payload: {
    message: string;
    locale: Locale;
    cat_id?: string | null;
    conversation_id?: string | null;
  }) =>
    request<AssistantChatResponse>('/assistant/chat', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
};
