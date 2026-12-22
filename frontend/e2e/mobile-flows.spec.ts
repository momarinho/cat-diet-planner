import { expect, test, type Page } from '@playwright/test';

const API_BASE = (process.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1').replace(
  /\/$/,
  '',
);

async function assertNoHorizontalOverflow(page: Page) {
  const overflow = await page.evaluate(() => {
    return document.documentElement.scrollWidth - document.documentElement.clientWidth;
  });
  expect(overflow).toBeLessThanOrEqual(1);
}

test.describe('CatDiet Planner — Mobile E2E (390x844)', () => {
  test('full mobile journey: i18n, cat + vet report, foods/toxicity, plan/log/transition, assistant', async ({
    page,
    request,
  }) => {
    const consoleErrors: string[] = [];
    const pageErrors: string[] = [];
    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        const text = msg.text();
        // Ignore expected HTTP 400 log when testing toxic custom food rejection.
        if (!text.includes('status of 400')) {
          consoleErrors.push(text);
        }
      }
    });
    page.on('pageerror', (err) => pageErrors.push(err.message));

    const catName = `E2EMochi${Date.now().toString().slice(-4)}`;
    let createdCatId: string | null = null;

    try {
      // 1. Landing on /cats + mobile shell + i18n toggle
      await page.goto('/cats');
      await expect(page.getByRole('heading', { name: 'Meus Gatos' })).toBeVisible();
      await assertNoHorizontalOverflow(page);

      await page.getByRole('button', { name: 'EN', exact: true }).click();
      await expect(page.getByRole('heading', { name: 'My Cats' })).toBeVisible();
      await page.getByRole('button', { name: 'PT', exact: true }).click();
      await expect(page.getByRole('heading', { name: 'Meus Gatos' })).toBeVisible();

      // 2. Create a cat with avatar picker
      await page.getByRole('button', { name: 'Novo', exact: true }).click();
      const modal = page.locator('form').last();
      await modal.getByLabel('Nome').fill(catName);
      await modal.getByRole('button', { name: 'Siamês' }).click();
      await modal.getByLabel('Peso atual (kg)').fill('4.8');
      await modal.getByLabel('Peso ideal (kg)').fill('4.2');
      const createRespPromise = page.waitForResponse(
        (res) => res.url().endsWith('/api/v1/cats') && res.request().method() === 'POST',
      );
      await modal.getByRole('button', { name: 'Salvar' }).click();
      const createResp = await createRespPromise;
      expect(createResp.status()).toBe(201);
      createdCatId = ((await createResp.json()) as { id: string }).id;

      await expect(page.getByRole('heading', { name: catName })).toBeVisible();
      await assertNoHorizontalOverflow(page);

      // Log a check-in weight
      await page.getByRole('button', { name: 'Registrar peso e humor de hoje' }).click();
      const checkinForm = page.locator('form').last();
      await checkinForm.getByLabel('Peso atual (kg)').fill('4.75');
      await checkinForm.getByRole('button', { name: 'Salvar check-in' }).click();
      await expect(page.getByText('Check-in salvo!')).toBeVisible();

      // Open printable Vet Report page
      await page.getByRole('button', { name: 'Relatório vet' }).click();
      await expect(
        page.getByRole('heading', { name: 'Relatório Nutricional Veterinário' }),
      ).toBeVisible();
      await expect(page.getByText('Imprimir / PDF')).toBeVisible();
      await expect(page.getByText('RER')).toBeVisible();
      await assertNoHorizontalOverflow(page);

      // 3. Foods & Safety: toxicity checker + toxic custom food rejection
      await page.getByRole('link', { name: 'Comida' }).click();
      await expect(page.getByRole('heading', { name: 'Comida & Segurança' })).toBeVisible();
      await expect(page.getByText('PROIBIDO • CRÍTICO')).toBeVisible();
      await assertNoHorizontalOverflow(page);

      await page.getByRole('button', { name: 'Nova ração' }).click();
      const foodForm = page.locator('form').last();
      await foodForm
        .getByLabel('Leitura assistida de rótulo (OCR / texto)')
        .fill('Ração Teste OCR\nProteína bruta: 32%\nEnergia metabolizável: 3.600 kcal/kg');
      await foodForm.getByRole('button', { name: 'Extrair dados' }).click();
      await expect(foodForm.getByText(/Revise todos os valores antes de salvar/)).toBeVisible();
      await expect(foodForm.getByLabel('Energia (kcal/100g)')).toHaveValue('360');
      await foodForm.getByLabel('Nome da ração').fill('Patê Tóxico E2E');
      await foodForm.getByLabel('Energia (kcal/100g)').fill('95');
      await foodForm.getByLabel('Ingredientes do rótulo').fill('frango, água, alho em pó');
      await foodForm.getByRole('button', { name: 'Salvar no catálogo' }).click();
      await expect(foodForm.getByRole('alert')).toContainText('ingrediente tóxico');
      await foodForm.getByRole('button', { name: 'Fechar' }).click();

      // Open food detail sheet & send to plan
      await page.getByRole('button', { name: /Ração Seca Adulto Salmão/ }).click();
      await expect(page.getByRole('button', { name: 'Usar no plano' })).toBeVisible();
      await page.getByRole('button', { name: 'Usar no plano' }).click();

      // 4. Plans: save v1, Daily Log, Gradual Transition
      await expect(page.getByRole('heading', { name: `Plano de ${catName}` })).toBeVisible();
      await expect(page.getByText('Cálculo exato por código')).toBeVisible();
      await page.getByRole('button', { name: 'Criar plano (v1)' }).click();
      await expect(page.getByText('v1 • Ativo')).toBeVisible();
      await assertNoHorizontalOverflow(page);

      // Daily Log sub-tab
      await page.getByRole('tab', { name: 'Diário' }).click();
      await expect(page.getByRole('heading', { name: 'Diário alimentar' })).toBeVisible();
      const logForm = page.locator('form').last();
      await logForm.getByLabel('Servido (g)').fill('20');
      await logForm.getByLabel('Sobra (g)').fill('5');
      await logForm.getByRole('button', { name: 'Salvar refeição' }).click();
      await expect(page.getByText('75%', { exact: true })).toBeVisible();
      await expect(page.getByText('15g', { exact: true })).toBeVisible();
      await assertNoHorizontalOverflow(page);

      // Delete the logged meal
      await page.getByRole('button', { name: 'Excluir' }).first().click();
      await expect(page.getByText('Nenhuma refeição registrada neste dia.')).toBeVisible();

      // Transition sub-tab
      await page.getByRole('tab', { name: 'Transição' }).click();
      await expect(page.getByRole('heading', { name: 'Transição gradual' })).toBeVisible();
      await page.getByRole('button', { name: '10 dias' }).click();
      await expect(page.getByText('Dia 10')).toBeVisible();
      await expect(page.getByText('80% Antiga / 20% Nova').first()).toBeVisible();
      await assertNoHorizontalOverflow(page);

      // 5. Assistant: multi-turn follow-up + garlic block
      await page.getByRole('link', { name: 'Assistente' }).click();
      await expect(page.getByRole('heading', { name: 'Assistente CatDiet' })).toBeVisible();

      const composer = page.getByRole('textbox');
      await composer.fill(
        'Calcule um mix 70/30 para 180 kcal com seca 360 kcal/100g e úmida 85 kcal/100g em 3 refeições.',
      );
      await page.getByRole('button', { name: 'Send message' }).click();
      await expect(page.getByRole('button', { name: 'Aplicar rascunho no Plano' })).toBeVisible();

      await composer.fill('E se mudar para 4 refeições?');
      await page.getByRole('button', { name: 'Send message' }).click();
      await expect(page.getByText(/draft\(70%, 4 meals\)/)).toBeVisible();

      await page.getByRole('button', { name: 'Posso dar alho?' }).click();
      await expect(page.getByRole('alert').filter({ hasText: 'BLOQUEIO' }).first()).toBeVisible();
      await assertNoHorizontalOverflow(page);

      expect(pageErrors).toEqual([]);
      expect(consoleErrors).toEqual([]);
    } finally {
      if (createdCatId) {
        await request.delete(`${API_BASE}/cats/${createdCatId}`);
      }
    }
  });
});
