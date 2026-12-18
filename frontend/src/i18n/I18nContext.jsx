import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { translations } from "./translations";

const I18nContext = createContext(null);

export function I18nProvider({ children }) {
  const [lang, setLang] = useState(() => localStorage.getItem("zakati_lang") || "fr");

  useEffect(() => {
    const dir = lang === "ar" ? "rtl" : "ltr";
    document.documentElement.lang = lang;
    document.documentElement.dir = dir;
    localStorage.setItem("zakati_lang", lang);
  }, [lang]);

  const value = useMemo(() => {
    const dict = translations[lang] || translations.fr;
    const formatTnd = (amount) => {
      const locale = lang === "en" ? "en-TN" : "fr-TN";
      return new Intl.NumberFormat(`${locale}-u-nu-latn`, {
        style: "currency",
        currency: "TND",
        minimumFractionDigits: 3,
        maximumFractionDigits: 3,
      }).format(amount);
    };

    return {
      lang,
      dir: lang === "ar" ? "rtl" : "ltr",
      setLang,
      t: dict,
      formatTnd,
    };
  }, [lang]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used within I18nProvider");
  return ctx;
}
