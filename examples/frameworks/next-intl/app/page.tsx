import { useTranslations } from "next-intl";

export default function Home() {
  const t = useTranslations("home");
  return (
    <main>
      <h1>{t("title")}</h1>
      <button>{t("cta")}</button>
      <p>Your account settings were saved successfully.</p>
    </main>
  );
}
