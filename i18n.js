/**
 * Lightweight i18n module.
 * Loads locale JSON files and provides a t() translation function.
 * Supports simple {param} interpolation.
 */

const I18N_DEFAULT_LOCALE = "fr";
const I18N_FALLBACK_LOCALE = "en";

let _strings = {};
let _currentLocale = I18N_DEFAULT_LOCALE;

/**
 * Load a locale file and set it as current.
 * Falls back to English if the locale file is not found.
 */
async function loadLocale(locale) {
  try {
    const res = await fetch(`./i18n/${locale}.json`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    _strings = await res.json();
    _currentLocale = locale;
  } catch (e) {
    if (locale !== I18N_FALLBACK_LOCALE) {
      console.warn(`[i18n] Could not load "${locale}", falling back to "${I18N_FALLBACK_LOCALE}"`);
      await loadLocale(I18N_FALLBACK_LOCALE);
    } else {
      console.error("[i18n] Could not load fallback locale:", e);
      _strings = {};
    }
  }
}

/**
 * Translate a key with optional parameter interpolation.
 * @param {string} key - The i18n key (e.g. "insight.cpu_cruise_ok")
 * @param {object} params - Optional parameters for interpolation
 * @returns {string}
 *
 * @example
 * t("insight.cpu_cruise_ok", { value: 72, target: 75 })
 * // → "Excellent CPU cruise temperature (72°C). ..."
 */
function t(key, params = {}) {
  let str = _strings[key] ?? `[${key}]`;
  for (const [k, v] of Object.entries(params)) {
    str = str.replaceAll(`{${k}}`, v);
  }
  return str;
}

function currentLocale() {
  return _currentLocale;
}

export { loadLocale, t, currentLocale };
