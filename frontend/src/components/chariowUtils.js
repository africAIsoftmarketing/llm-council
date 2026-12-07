// v46 Chariow helpers shared by the Credits page and the checkout form.

// Countries offered for the phone number Chariow requires (ISO alpha-2 + dial code).
export const CHARIOW_COUNTRIES = [
  ['BF', 'Burkina Faso', '+226'], ['CI', "Côte d'Ivoire", '+225'], ['SN', 'Sénégal', '+221'],
  ['ML', 'Mali', '+223'], ['BJ', 'Bénin', '+229'], ['TG', 'Togo', '+228'], ['NE', 'Niger', '+227'],
  ['GN', 'Guinée', '+224'], ['CM', 'Cameroun', '+237'], ['GA', 'Gabon', '+241'],
  ['CG', 'Congo', '+242'], ['CD', 'RD Congo', '+243'], ['GH', 'Ghana', '+233'], ['NG', 'Nigeria', '+234'],
  ['MA', 'Maroc', '+212'], ['TN', 'Tunisie', '+216'], ['DZ', 'Algérie', '+213'],
  ['CA', 'Canada', '+1'], ['US', 'États-Unis', '+1'], ['FR', 'France', '+33'], ['BE', 'Belgique', '+32'],
  ['CH', 'Suisse', '+41'],
];

export function formatChariowPrice(value, currency, locale) {
  const n = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }).format(Number(value) || 0);
  return currency === 'XOF' ? `${n} F CFA` : `${n} ${currency}`;
}
