import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import LanguageDetector from 'i18next-browser-languagedetector';
import en from './en.json';
import fr from './fr.json';

// The product name is a brand and must stay identical across languages.
export const BRAND = 'AI Delphi Council';

i18n
  .use(LanguageDetector)
  .use(initReactI18next)
  .init({
    resources: {
      en: { translation: en },
      fr: { translation: fr },
    },
    fallbackLng: 'en',
    supportedLngs: ['en', 'fr'],
    interpolation: {
      escapeValue: false,
      defaultVariables: { brand: BRAND },
    },
    detection: {
      order: ['localStorage', 'navigator'],
      lookupLocalStorage: 'app_lang',
      caches: ['localStorage'],
    },
  });

// Keep <html lang> in step with the interface language (accessibility, SEO).
const syncHtmlLang = (lng) => {
  try {
    if (typeof document !== 'undefined' && lng) {
      document.documentElement.lang = lng.startsWith('fr') ? 'fr' : 'en';
    }
  } catch { /* non-blocking */ }
};
syncHtmlLang(i18n.resolvedLanguage || i18n.language);
i18n.on('languageChanged', syncHtmlLang);

export default i18n;
