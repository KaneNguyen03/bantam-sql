import { defineConfig, globalIgnores } from "eslint/config";
import tseslint from "typescript-eslint";
import noComments from "./tools/no-comments.ts";

export const ignores = globalIgnores([
  "site/dist/",
  ".wrangler/",
  ".venv/",
  "worker-configuration.d.ts",
]);

export const localPlugin = {
  plugins: { local: { rules: { "no-comments": noComments } } },
};

export default defineConfig(ignores, tseslint.configs.strict, localPlugin, {
  linterOptions: {
    reportUnusedDisableDirectives: "error",
    reportUnusedInlineConfigs: "error",
  },
});
