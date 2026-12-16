// Plafonds de dépense (2 $/jour, 25 $/mois) et limite de débit, stockés dans la table D1 `kv`.
import { PRICES } from './llm.js';

export const CAPS = { day: 2, month: 25 };
export const RATE_PER_MINUTE = 12;
const MICRO = 1e6;

export const priceUsd = (provider, usage) => {
  const p = PRICES[provider] || PRICES.claude;
  return ((usage.input || 0) * p.input + (usage.output || 0) * p.output) / 1e6;
};
// Estimation avant l'appel : ~3 caractères par jeton en entrée + le maximum de jetons en sortie.
export const estimateUsd = (provider, chars, maxTokens) => priceUsd(provider, { input: Math.ceil(chars / 3), output: maxTokens });

export function createBudget(state, now = () => Date.now(), caps = CAPS) {
  const t = () => new Date(now()).toISOString();
  const keys = () => ({ day: 'budget:' + t().slice(0, 10), month: 'budget:' + t().slice(0, 7) });
  const read = async k => ((await state.get(k))?.value?.micro) || 0;
  return {
    async status() {
      const k = keys(); const [d, m] = [await read(k.day), await read(k.month)];
      return { day: { spent: d / MICRO, cap: caps.day }, month: { spent: m / MICRO, cap: caps.month },
        remaining: Math.max(0, Math.min(caps.day - d / MICRO, caps.month - m / MICRO)) };
    },
    async check(estimate) {
      const s = await this.status();
      if (s.day.spent + estimate > caps.day) return { ok: false, message: 'Plafond du jour atteint (' + caps.day + ' $). Réessaie demain.' };
      if (s.month.spent + estimate > caps.month) return { ok: false, message: 'Plafond du mois atteint (' + caps.month + ' $). L’assistant reprend le mois prochain.' };
      return { ok: true };
    },
    async record(usd) {
      const k = keys(); const add = Math.round(usd * MICRO);
      for (const key of [k.day, k.month]) await state.set(key, { micro: (await read(key)) + add }, 'budget');
    },
    async allowRate(role) {
      const key = 'rate:' + role + '-' + t().slice(0, 16).replace(/[^0-9]/g, '');
      const n = ((await state.get(key))?.value?.n) || 0;
      if (n >= RATE_PER_MINUTE) return false;
      await state.set(key, { n: n + 1 }, 'budget');
      return true;
    },
  };
}
