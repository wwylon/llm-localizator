import { Trans, useLingui } from "@lingui/react/macro";

export default function App() {
  const { t } = useLingui();
  return (
    <div>
      <h1><Trans>Welcome to the dashboard</Trans></h1>
      <button aria-label={t`Open settings`}>*</button>
      <p>Your trial ends in three days.</p>
    </div>
  );
}
