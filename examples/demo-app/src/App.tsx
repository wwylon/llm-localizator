import { useTranslations } from "next-intl";

export function App() {
  const t = useTranslations();
  return (
    <main>
      <h1>{t("app.title")}</h1>
      <button type="button">{t("app.save")}</button>
      {/* Intentionally hardcoded for scanner demos: */}
      <p>Thanks for visiting</p>
    </main>
  );
}
