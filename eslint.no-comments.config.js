import { defineConfig } from "eslint/config";
import tseslint from "typescript-eslint";
import { ignores, localPlugin } from "./eslint.config.js";

export default defineConfig(ignores, localPlugin, {
  files: ["**/*.{js,mjs,cjs,ts,mts,cts,tsx}"],
  languageOptions: { parser: tseslint.parser },
  linterOptions: { noInlineConfig: true },
  rules: { "local/no-comments": "error" },
});
