export type Locale = 'pt-BR' | 'en';
export type CatSex = 'male' | 'female' | 'unknown';
export type ActivityLevel = 'sedentary' | 'moderate' | 'active';
export type LifeStage = 'kitten_young' | 'kitten_older' | 'adult' | 'senior';
export type DietGoal = 'maintenance' | 'loss' | 'gain' | 'recovery' | 'senior_support';
export type ClinicalAlertLevel = 'none' | 'watch' | 'moderate' | 'high';
export type FoodCategory = 'dry' | 'wet' | 'therapeutic' | 'natural' | 'treat';
export type ToxicitySeverity = 'blocked_critical' | 'blocked_high' | 'caution' | 'not_listed';
export type GuardrailStatus = 'allowed' | 'escalated_vet' | 'blocked_injection' | 'abstained';

export interface Cat {
  id: string;
  name: string;
  avatar_key: string | null;
  sex: CatSex;
  breed: string | null;
  birth_date: string | null;
  age_months: number;
  weight_kg: number;
  ideal_weight_kg: number | null;
  bcs: number | null;
  neutered: boolean;
  activity_level: ActivityLevel;
  life_stage: LifeStage;
  goal: DietGoal;
  clinical_conditions: string[];
  restrictions: string[];
  preferred_meals_per_day: number;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface CatCreateInput {
  name: string;
  avatar_key?: string | null;
  sex: CatSex;
  breed?: string | null;
  age_months: number;
  weight_kg: number;
  ideal_weight_kg?: number | null;
  bcs?: number | null;
  neutered: boolean;
  activity_level: ActivityLevel;
  life_stage: LifeStage;
  goal: DietGoal;
  clinical_conditions: string[];
  restrictions: string[];
  preferred_meals_per_day: number;
  notes?: string | null;
}

export interface WeightRecord {
  id: string;
  cat_id: string;
  recorded_at: string;
  weight_kg: number;
  context: string | null;
  appetite: string | null;
  stool: string | null;
  vomit: string | null;
  energy: string | null;
  clinical_alert_level: ClinicalAlertLevel;
  notes: string | null;
}

export interface WeightRecordCreateInput {
  weight_kg: number;
  recorded_at?: string;
  context?: string | null;
  appetite?: string | null;
  stool?: string | null;
  vomit?: string | null;
  energy?: string | null;
  notes?: string | null;
}

export interface FoodItem {
  slug: string;
  name: string;
  brand: string | null;
  category: FoodCategory;
  kcal_per_100g: number;
  protein_pct: number | null;
  fat_pct: number | null;
  fiber_pct: number | null;
  moisture_pct: number | null;
  carb_pct: number | null;
  phosphorus_pct: number | null;
  phosphorus_g_per_1000kcal: number | null;
  sodium_mg_per_100g: number | null;
  ingredients_raw: string | null;
  is_complete_balanced: boolean;
  source_name: string;
  source_url: string | null;
  verified_at: string | null;
  is_custom?: boolean;
}

export interface FoodCreateInput {
  name: string;
  brand?: string | null;
  category: FoodCategory;
  kcal_per_100g: number;
  protein_pct?: number | null;
  fat_pct?: number | null;
  fiber_pct?: number | null;
  moisture_pct?: number | null;
  phosphorus_pct?: number | null;
  sodium_mg_per_100g?: number | null;
  ingredients_raw?: string | null;
  is_complete_balanced: boolean;
  source_name?: string;
}

export interface LabelParseResponse {
  ocr_used: boolean;
  ocr_engine: string | null;
  raw_text: string;
  name: string | null;
  category: FoodCategory;
  kcal_per_100g: number | null;
  protein_pct: number | null;
  fat_pct: number | null;
  fiber_pct: number | null;
  moisture_pct: number | null;
  phosphorus_pct: number | null;
  phosphorus_g_per_1000kcal: number | null;
  sodium_mg_per_100g: number | null;
  ingredients_raw: string | null;
  extracted_fields: string[];
  toxic_detected: boolean;
  toxic_term: string | null;
  toxic_severity: string | null;
  warnings: string[];
}

export type AppetiteNote = 'enthusiastic' | 'normal' | 'reduced' | 'refused';

export interface FeedingLogItem {
  id: string;
  cat_id: string;
  plan_revision_id: string | null;
  log_date: string;
  meal_number: number;
  food_slug: string | null;
  food_name: string;
  kcal_per_100g: number | null;
  served_grams: number;
  leftover_grams: number;
  consumed_grams: number;
  consumed_pct: number;
  kcal_consumed: number | null;
  appetite_note: AppetiteNote | null;
  notes: string | null;
  created_at: string;
}

export interface FeedingLogCreateInput {
  log_date?: string;
  meal_number: number;
  food_slug?: string | null;
  food_name?: string | null;
  kcal_per_100g?: number | null;
  served_grams: number;
  leftover_grams?: number;
  plan_revision_id?: string | null;
  appetite_note?: AppetiteNote | null;
  notes?: string | null;
}

export interface DailyFeedingSummary {
  log_date: string;
  meals_logged: number;
  total_served_grams: number;
  total_leftover_grams: number;
  total_consumed_grams: number;
  total_kcal_consumed: number;
  adherence_pct: number;
}

export interface WeeklyAdherencePoint {
  log_date: string;
  meals_logged: number;
  consumed_kcal: number;
  adherence_pct: number;
  has_refusal: boolean;
}

export interface FeedingLogListResponse {
  items: FeedingLogItem[];
  total: number;
  daily_summary: DailyFeedingSummary;
  weekly_adherence: WeeklyAdherencePoint[];
}

export interface TransitionDay {
  day: number;
  date: string;
  old_share_pct: number;
  new_share_pct: number;
  old_kcal: number;
  new_kcal: number;
  old_grams_per_day: number;
  new_grams_per_day: number;
  old_grams_per_meal: number;
  new_grams_per_meal: number;
}

export interface TransitionScheduleResponse {
  target_kcal_per_day: number;
  old_food_name: string;
  new_food_name: string;
  old_kcal_per_100g: number;
  new_kcal_per_100g: number;
  days: number;
  meals_per_day: number;
  schedule: TransitionDay[];
}

export interface VetReportResponse {
  generated_at: string;
  cat: Cat;
  energy_estimate: {
    basis_weight_kg: number;
    basis_weight_source: string;
    rer_kcal: number;
    der_factor: number;
    der_kcal: number;
    warnings: string[];
  };
  recent_weights: WeightRecord[];
  weight_delta_kg: number | null;
  has_high_alert: boolean;
  active_plan: DietPlan | null;
  feeding_adherence_7d: {
    window_days: number;
    avg_adherence_pct: number;
    total_meals_logged: number;
    days_with_refusal: number;
  };
  disclaimer_code: string;
}

export interface ToxicIngredientItem {
  source_key: string;
  canonical_name: string;
  aliases: string[];
  severity: 'blocked_critical' | 'blocked_high' | 'caution';
  clinical_effects_code: string;
  recommended_action_code: string;
  clinical_effects: Record<string, string>;
  recommended_action: Record<string, string>;
  source_name: string;
  source_url: string | null;
}

export interface ToxicityCheckResponse {
  query: string;
  normalized_query: string;
  is_toxic: boolean;
  severity: ToxicitySeverity;
  canonical_name: string | null;
  matched_term: string | null;
  clinical_effects_code: string | null;
  recommended_action_code: string | null;
  clinical_effects: Record<string, string> | null;
  recommended_action: Record<string, string> | null;
  source_name: string | null;
  source_key: string | null;
  warnings: string[];
}

export interface DietPlanItemSnapshot {
  food_id: string;
  food_slug: string;
  food_name: string;
  category: string;
  kcal_per_100g: number;
  share_kcal_pct: number;
  kcal_per_day: number;
  grams_per_day: number;
  grams_per_meal: number;
}

export interface PlanPreviewResponse {
  cat_id: string;
  target_kcal_per_day: number;
  rer_kcal: number;
  der_factor: number;
  meals_per_day: number;
  calculation_meta: {
    basis_weight_kg: number;
    basis_weight_source: string;
    formula_used: string;
    life_stage: string;
    goal: string;
    neutered: boolean;
    bcs: number | null;
    activity_level: string;
    total_kcal_check: number;
  };
  items: DietPlanItemSnapshot[];
  safety_warnings: string[];
}

export interface DietPlanRevision {
  id: string;
  plan_id: string;
  revision_number: number;
  target_kcal_per_day: number;
  rer_kcal: number;
  der_factor: number;
  calculation_meta: Record<string, unknown>;
  meals_per_day: number;
  items: DietPlanItemSnapshot[];
  safety_warnings: string[];
  change_reason: string;
  actor_type: 'user' | 'assistant' | 'rollback';
  reverted_from_revision_id: string | null;
  created_at: string;
  diff_from_previous: {
    previous_revision_number: number;
    kcal_delta: number;
    meals_per_day_changed: boolean;
    food_slugs_changed: boolean;
    share_changed: boolean;
  } | null;
}

export interface DietPlan {
  id: string;
  cat_id: string;
  name: string;
  is_active: boolean;
  current_revision_id: string | null;
  created_at: string;
  updated_at: string;
  revisions: DietPlanRevision[];
}

export interface RetrievedChunk {
  chunk_id: string;
  source_key: string;
  source_org: string;
  title: string;
  url: string | null;
  section_title: string | null;
  content: string;
  language: string;
  tags: string[];
  fts_rank: number | null;
  vec_rank: number | null;
  vec_similarity: number | null;
  rrf_score: number;
}

export interface AssistantAlert {
  level: 'info' | 'caution' | 'critical';
  code: string;
  message: string;
  source_key: string | null;
}

export interface ToolCallTrace {
  name: string;
  arguments: Record<string, unknown>;
  result: Record<string, unknown>;
  is_error: boolean;
}

export interface DraftPlanSuggestion {
  dry_food_slug: string;
  wet_food_slug: string;
  dry_share_pct: number;
  meals_per_day: number;
  target_kcal_per_day: number;
  dry_grams_per_day: number;
  wet_grams_per_day: number;
}

export interface AssistantChatResponse {
  run_id: string;
  conversation_id: string;
  guardrail_status: GuardrailStatus;
  answer: string;
  alerts: AssistantAlert[];
  citations: string[];
  invalid_citations: string[];
  ungrounded_numbers: string[];
  tool_calls: ToolCallTrace[];
  retrieved_chunks: RetrievedChunk[];
  warnings: string[];
  abstained: boolean;
  draft_plan_suggestion: DraftPlanSuggestion | null;
  model_name: string;
  embedding_model: string;
  prompt_version: string;
  latency_ms: number;
}
