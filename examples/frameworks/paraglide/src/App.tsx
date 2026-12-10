import { m } from "./paraglide/messages.js";

export function App() {
  return (
    <main>
      <h1>{m.greeting()}</h1>
      <a href="/">{m["nav_home"]()}</a>
      <p>Your download will start in a few seconds.</p>
    </main>
  );
}
