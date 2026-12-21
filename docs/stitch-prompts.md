# Prompts de Telas — Google Stitch (App Mobile-First & Fofo)

Use sempre o **mesmo projeto** no Google Stitch para manter a identidade visual consistente entre todas as telas.
Esta versão foca em **cara de aplicativo real (Mobile 390×844, estilo app nativo/PWA)** com um clima **fofo, acolhedor e felino**, mantendo a **clareza e segurança clínica** nos números, alertas e citações.

*(Os prompts estão em inglês para maior precisão de layout no Stitch, com textos de exemplo em **pt-BR** e seletor `PT-BR | EN`.)*

**Dica de uso:** no Google Stitch, selecione o modo **App / Mobile (390×844)**, cole o **Prompt 0 + Tela 1 ou Tela 3** primeiro, e depois gere as outras telas no mesmo projeto.

---

## Prompt 0 — Design System & App Shell (Mobile-First, Cozy & Cute)

```text
Design a cozy, adorable, modern mobile app called "CatDiet Planner" (mobile app screen 390x844, native iOS/Android feel, light mode).
Vibe: A warm, charming Japanese-inspired pet-care app meets trustworthy veterinary nutrition guidance (similar warmth and polish to top modern habit/health apps). Friendly, soft, joyful, and easy to use with one thumb. NOT a cold hospital dashboard, NOT a dense desktop web table, NOT neon purple AI SaaS.

Color palette:
- App background: warm milk cream (#FFF9F3)
- Cards / Surfaces: pure white (#FFFFFF), generous border radius (20px-24px), very soft warm shadow (0 6px 20px rgba(92, 61, 46, 0.06)), delicate border (#F2E6DA)
- Primary accent: cozy tabby terracotta / coral-peach (#E07A5F) with soft tint (#FDECE7)
- Secondary accent: gentle matcha sage (#2F7D63) with soft tint (#E3F4EC)
- Playful accents: buttercream (#FFF2CC), soft lavender-milk (#F3EEFA), blush (#FCE6E8)
- Text: warm cocoa charcoal (#2D2420) primary, muted warm gray (#7A6B63) secondary
- Semantic safety colors (friendly yet unmistakable):
  - Safe / Grounded: #28805A on #E3F5EC
  - Caution / Watch: #B86207 on #FFF2CC
  - Critical / Toxic / Vet Alert: #C93838 on #FDE8E8

Typography & Iconography:
- Headings: friendly rounded sans-serif (Nunito or Fredoka)
- Body & numbers: clean rounded sans-serif (Nunito or Plus Jakarta Sans) with tabular numerals for kcal, grams, and weights.
- Cute minimal line icons with rounded caps; tasteful tiny paw-print / bowl / cat-ear micro accents (subtle, never cluttered).

Persistent Mobile App Chrome:
- Top bar (clean, airy, no heavy box): small rounded brand mark or active cat greeting ("Olá, Milo! 🐾"), compact pill toggle "PT | EN", and optional quick notification/info icon.
- Bottom Tab Navigation Bar (floating rounded white bar with subtle shadow, 4 icon+label tabs with soft pill highlight on active tab):
  1. Gatos (cat face icon)
  2. Comida (bowl/leaf icon)
  3. Planos (sparkle/calculator icon)
  4. Assistente (cute cat-chat icon)
- No left sidebar, no dense multi-column desktop spreadsheet layout. Use cards, pill chips, horizontal carousels, visual meters, and bottom-sheet drawers.
```

---

## Tela 1 — Gatos & Peso (`CatsPage`)

```text
Using the CatDiet Planner mobile app design system (390x844), design the "Gatos" (My Cats & Weight) home screen.

Layout (vertical scrollable mobile feed):
- Header: "Meus Gatos" + circular "+" button to add a new cat.
- Horizontal swipeable cat selector strip with cute circular illustrated/photo cat avatars inside soft pastel rings:
  - "Milo" (selected, warm terracotta ring + tiny crown/check badge)
  - "Luna" (soft lavender ring)
  - "+ Novo" dashed circle button
- Hero Cat Profile Card (warm white rounded 24px card with soft peach corner glow):
  - Cute avatar + "Milo" + playful subtitle "SRD • Macho • Castrado • 4 anos"
  - Soft pill tags: "Histórico urinário" (amber pill), "Sem frango" (blush pill)
  - 3 compact stat bubbles side by side:
    - Peso: "4,8 kg"
    - Ideal: "4,2 kg"
    - Meta: "Emagrecer"
  - Cute visual BCS Scale (1–9) card section showing rounded cat silhouettes from lean to chonky, highlighting "7/9 • Fofinho demais (Sobrepeso)".
- Weight Trend Card:
  - Smooth rounded terracotta line chart (6 months: 5,1 kg → 4,8 kg) with a soft dashed sage target line "Meta: 4,2 kg" and timeframe pills ("3M | 6M | 1A").
- Quick Weight Check-in CTA Card:
  - Prominent rounded button: "+ Registrar peso e humor de hoje" (opens a cozy bottom sheet).
- Compact recent check-in cards (no wide spreadsheet tables!):
  - Each row is a tidy card showing date, "4,80 kg", small cute mood chips ("Apetite OK", "Energia alta", "Normal") and subtle amber badge when attention is needed.
- Cute soft amber mini tip card: "Jejum por mais de 24h? Fale com o veterinário na hora."
- Bottom Tab Navigation Bar with "Gatos" active.
```

---

## Tela 2 — Comida & Verificador de Tóxicos (`FoodsPage`)

```text
Using the CatDiet Planner mobile app design system (390x844), design the "Comida" (Food Catalog & Toxicity Checker) mobile screen.

Layout (vertical scrollable mobile feed):
- Header: "Comida & Segurança"
- Cute rounded segmented pill toggle:
  - "Rações (18)" [Active]
  - "Tóxicos (15)"
- Prominent rounded search bar with magnifying glass: "Buscar ração, marca ou ingrediente..."
- Featured Card at top — "Posso dar isso pro meu gato?":
  - Playful yet protective soft-cream card with a cute shield-paw icon.
  - Inline quick-check input pre-filled with "cebola em pó".
  - Instant cute-but-serious Berry Red Alert Card below it:
    - Pill badge: "PROIBIDO • CRÍTICO"
    - "Cebola em pó (Allium cepa)"
    - Short friendly warning: "Perigoso mesmo em pouquinho! Pode causar anemia nos gatinhos."
    - Action line: "Retire da dieta e procure o vet se ele comeu."
    - Tiny source chip: "ASPCA • Toxicology"
  - Quick test pill chips row (horizontal scroll): "Alho", "Uva", "Lírio", "Chocolate", "Xilitol".
- Filter chips strip (horizontal scroll): "Todas", "Seca", "Úmida", "Renal", "Completa".
- Food Item Cards List (stacked mobile cards, NO wide table!):
  - Each card has a cute soft rounded icon badge (kibble bowl for Seca, pouch/can for Úmida, leaf-heart for Terapêutica), food name + brand, small sage badge "Completa", and 3 tidy metric pills in tabular numerals:
    - "360 kcal/100g"
    - "32% prot."
    - "Fósforo OK" (green dot) or "Baixo fósforo" (sage badge)
  - Tiny source pill at corner: "Rótulo".
- Bottom Tab Navigation Bar with "Comida" active.
```

---

## Tela 3 — Planos & Calculadora Fofa (`PlansPage`)

```text
Using the CatDiet Planner mobile app design system (390x844), design the "Planos" (Diet Plan, Deterministic Calculator & Revisions) mobile screen.

Layout (vertical scrollable mobile feed):
- Header: "Plano do Milo" with tiny cat avatar + pill badge "v3 • Ativo".
- Big Cozy Daily Goal Hero Card (soft sage-cream gradient card, rounded 24px):
  - Small badge: "Cálculo exato por código 🔒" (reassuring trust chip, NOT LLM).
  - Big friendly rounded number: "164,3 kcal/dia"
  - Friendly formula pill underneath: "RER 205,4 × 0,8 = 164,3 (peso ideal 4,2 kg)"
  - Compact row of editable chips: "Adulto", "Castrado", "BCS 7/9", "3 refeições/dia".
- Visual Mixed Feeding Card ("Tigelinha do dia"):
  - Cute split progress bar / bowl meter showing:
    - Terracotta side: "65% Ração seca (106,8 kcal)"
    - Sage side: "35% Sachê úmido (57,5 kcal)"
  - Friendly interactive slider to adjust Dry vs Wet mix.
  - Two cozy food portion sub-cards side by side:
    - Card 1 (Seca): bowl icon, "29,7 g/dia", subtitle "9,9 g por refeição"
    - Card 2 (Úmida): pouch icon, "67,6 g/dia", subtitle "22,5 g por refeição"
  - Primary rounded terracotta CTA button: "Salvar nova versão (v4)".
- Version History & Rollback Card ("Histórico de mudanças"):
  - Cozy vertical timeline with cute colored dots:
    - v3 (Atual) — chip "Assistente" — "164,3 kcal (65/35)"
    - v2 — chip "Você" — "185,0 kcal (70/30)" — small diff pill "-20,7 kcal" + soft pill button "Restaurar"
    - v1 — chip "Você" — "205,4 kcal (100% seca)" + soft pill button "Restaurar"
  - Tiny reassuring footnote: "Restaurar cria a v4 sem apagar o histórico."
- Bottom Tab Navigation Bar with "Planos" active.
```

---

## Tela 4 — Assistente IA Fofo & Confiável (`AssistantPage`)

```text
Using the CatDiet Planner mobile app design system (390x844), design the "Assistente" (Cute, Grounded RAG Cat Nutrition Assistant) mobile chat screen.

Vibe: Feels like chatting with a super sweet, smart, safety-conscious feline nutrition helper — warm rounded bubbles, cute tiny cat-helper avatar, yet transparently showing exact code calculations, clickable source chips, and real safety shields.

Layout:
- Top bar: cute cat-helper avatar + "Assistente CatDiet" + subtle pill "Milo • 4,8 kg • PT-BR". Tiny info icon showing "Base: WSAVA • FEDIAF • AAFCO".
- Scrollable chat feed:
  - User message bubble (soft terracotta tint, rounded 20px, right aligned):
    "Quero fazer 60% seca e 40% úmida pro Milo emagrecer. Posso pôr um pouquinho de alho pra dar sabor?"
  - Assistant message (white rounded 22px card, left aligned, small cute cat avatar):
    - Top safety alert banner inside card (berry coral-red soft box, rounded 14px):
      "🛑 Alho é tóxico para gatos! Não coloque na comida (risco de anemia)." + tiny clickable source chip "[TOXICOLOGY]"
    - Friendly concise answer using exact tool numbers:
      "Para o Milo (peso ideal 4,2 kg), a meta é **164,3 kcal/dia**:
      • **27,4 g/dia** de ração seca
      • **77,3 g/dia** de sachê úmido"
    - Inline cute clickable source pills: "[WSAVA-2011]" "[FEDIAF-2024]" (tapping opens a bottom sheet with the retrieved excerpt & RRF score!).
    - Collapsible trust accordion pill (tappable, shown expanded softly):
      "✓ 3 cálculos feitos por código"
      - `toxicity("alho")` → `BLOQUEADO`
      - `energy(4.2 kg, BCS 7)` → `164.3 kcal`
      - `mix(60/40)` → `27.4g seca • 77.3g úmida`
    - Friendly secondary button inside card: "Aplicar rascunho no Plano v4"
  - Quick compact preview pill/card of safety escalation (optional subtle example):
    - Soft amber/coral rounded banner: "⚠️ Jejum acima de 24h exige veterinário imediatamente."
- Bottom area (above Tab Navigation Bar):
  - Horizontal quick-suggestion chips: "Mix 70/30", "Checar alimento", "Fósforo renal?"
  - Rounded white pill chat composer ("Pergunte sobre a dieta do Milo...") with circular terracotta send button.
- Bottom Tab Navigation Bar with "Assistente" active.
```

---

## Variações úteis (opcionais)

- **Bottom sheet de Check-in de Peso (Tela 1):**
  ```text
  Design a cozy mobile bottom-sheet modal (390x844 overlay) for "Registrar peso e humor do Milo" using the CatDiet Planner design system: large rounded weight stepper (4.80 kg), date pill, cute icon chips for Apetite (Ótimo / Normal / Pouco), Fezes, Vômito and Energia, short notes field, and a warm terracotta "Salvar check-in" button.
  ```
- **Bottom sheet de Evidências RAG (Tela 4):**
  ```text
  Design a cozy mobile bottom-sheet modal (390x844 overlay) titled "De onde veio essa resposta?" showing 3 grounded citation cards (WSAVA, FEDIAF, TOXICOLOGY) with short excerpts, language tag (pt-BR), hybrid search score badge (FTS + pgvector), and green guardrail pills ("Citações válidas", "Cálculo via código", "Injection OK").
  ```
- **Estado de recusa segura (`abstain`) na Tela 4:**
  ```text
  Create a cozy mobile card state inside the Assistant chat where the user asks for an antibiotic dosage and the cute assistant politely refuses because the curated base has no medication evidence, gently advising a veterinarian visit.
  ```
- **Aba "Tóxicos (15)" aberta na Tela 2:**
  ```text
  Create a variation of the "Comida" mobile screen with the "Tóxicos (15)" tab active, showing cozy stacked rounded alert cards for Cebola, Alho, Uva, Lírio, and Chocolate with severity pill badges, PT-BR/EN aliases, and source chips.
  ```
