import { Trans, useLingui } from "@lingui/react/macro";

export default function Settings() {
  const { t } = useLingui();
  const label = msg`Saved to your library`;
  return (
    <div>
      <h1><Trans>Account settings</Trans></h1>
      <button aria-label={t`Open the settings panel`}>*</button>
      <p>Changes apply after you sign in again.</p>
      <span title={`Last saved by ${user}`}>{label}</span>
    </div>
  );
}
