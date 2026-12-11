# LLM Localizator for VS Code

Find the texts in your code that are not translated yet, fix them, and localize the rest, without leaving the editor.

Everything runs on your own computer. The extension talks only to your own `llm-localizator web` server on the
loopback address (`127.0.0.1`). Nothing is sent anywhere else.

## 1. Install and set up

1. Install the engine: `pip install llm-localizator`.
2. Install this extension from the `.vsix` file:

   ```
   code --install-extension llm-localizator-0.1.0.vsix
   ```

3. Open your project folder in VS Code.
4. In a terminal, start the server and copy the **session token** it prints:

   ```
   llm-localizator web --port 8770 --no-browser
   ```

5. In VS Code press `Ctrl+Shift+P`, run **LLM Localizator: Set Session Token**, and paste the token.
   VS Code keeps it in its secret storage.

The first time you run a command, the extension finds the project for your open folder. If the folder is not a
project yet, it offers **Create a project from this folder**. It shows what it found and asks before it writes
anything. Use **Select Project** to switch later. If the server runs on another port, change the setting
`llmLocalizator.baseUrl`.

## 2. Look for hardcoded texts

Run **LLM Localizator: Hardcoded Strings**. The Explorer sidebar shows a list of texts that are written directly
in your code, grouped by file, with line numbers and a confidence level.

- Click a row to open the file at that line, with the text selected.
- Fix it by hand (usually: replace the text with a translation key).
- Go to the next or previous string with the arrow buttons in the list or at the top of the editor,
  or with `Alt+F8` and `Shift+Alt+F8`.
- Press the refresh button in the list to scan again after your edits.

## 3. Localize the rest

Once the texts are in message files, check and finish the translation:

| Command | What it does |
|---|---|
| **Status** | Prints translation coverage per language in the "LLM Localizator" output panel. |
| **Validate Catalogues** | Prints the problems found (placeholders, plurals, length, terms). |
| **Open Review UI** | Opens the review screen in your web browser. Review and edit translations there, and start translating the missing ones from its Operations page. |

You can also translate from a terminal: `llm-localizator translate`. The extension does not start translations
itself yet.

Example: after **Status**, the "LLM Localizator" output panel (View, Output) lists each language with its
percentage done, how many strings are done, stale, missing or still in English, and which models translated them.

## All commands

Set Session Token, Select Project, Status, Validate Catalogues, Hardcoded Strings, Next / Previous Hardcoded
String, Open Review UI.

## Status

Version 0.1.0 is on the Visual Studio Marketplace (publisher `wwylon`, published 2026-12-10). Install it from the Extensions view: search for "LLM Localizator".

## For developers

```
npm install && npm run compile
npx @vscode/vsce package
```

Press F5 in this folder to run the extension in a second VS Code window.
