import { useTranslation } from "react-i18next";

export default function App() {
  const { t } = useTranslation("common");
  return (
    <div>
      <h1>{t("greeting")}</h1>
      <button>{t("logout")}</button>
      <p>Your password must contain at least eight characters.</p>
    </div>
  );
}
