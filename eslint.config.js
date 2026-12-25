import { defineConfig, globalIgnores } from "eslint/config";
import tseslint from "typescript-eslint";
import noComments from "./tools/no-comments.ts";

export default defineConfig(
  globalIgnores([
    "site/dist/",
    ".wrangler/",
    ".venv/",
    "worker-configuration.d.ts",
  ]),
  tseslint.configs.strict,
  {
    plugins: { local: { rules: { "no-comments": noComments } } },
    rules: { "local/no-comments": "error" },
    linterOptions: { reportUnusedDisableDirectives: "error" },
  },
);
