import { ESLint } from "eslint";
import { describe, expect, it } from "vitest";

const eslint = new ESLint();

const ruleIdsFor = async (filePath: string, code: string) => {
  const [result] = await eslint.lintText(code, { filePath });
  return result?.messages.map((message) => message.ruleId) ?? [];
};

describe("local/no-comments", () => {
  it.each([
    ["narration", "export const total = 1; // add one\n"],
    ["banner", "/* ===== helpers ===== */\nexport const total = 1;\n"],
    [
      "commented-out code",
      "// export const old = 2;\nexport const total = 1;\n",
    ],
    [
      "unjustified suppression",
      "// eslint-disable-next-line @typescript-eslint/no-explicit-any\nexport const parse = (input: any) => input;\n",
    ],
    [
      "private doc comment",
      "/** Adds one. */\nconst addOne = (n: number) => n + 1;\nexport const two = addOne(1);\n",
    ],
    [
      "narration with an unlisted link",
      "// see https://example.com/post\nexport const total = 1;\n",
    ],
    [
      "commented-out url",
      '// const api = "https://example.com/v1";\nexport const total = 1;\n',
    ],
  ])("rejects a %s", async (_name, code) => {
    expect(await ruleIdsFor("worker/planted.ts", code)).toContain(
      "local/no-comments",
    );
  });

  it.each([
    [
      "licence header",
      "// SPDX-License-Identifier: MIT\nexport const total = 1;\n",
    ],
    [
      "documentation link",
      "// Workers Free allows 50 subrequests: https://developers.cloudflare.com/workers/platform/limits/\nexport const maxSubrequests = 50;\n",
    ],
    [
      "issue link",
      "// Tracked in https://github.com/KaneNguyen03/bantam-sql/issues/1\nexport const total = 1;\n",
    ],
    [
      "rfc link",
      "// Status codes follow https://www.rfc-editor.org/rfc/rfc9110\nexport const ok = 200;\n",
    ],
    [
      "justified suppression",
      "// eslint-disable-next-line @typescript-eslint/no-explicit-any -- the vendor callback is untyped\nexport const parse = (input: any) => input;\n",
    ],
    [
      "public doc comment",
      "/** Adds one to a count. */\nexport const addOne = (n: number) => n + 1;\n",
    ],
  ])("accepts a %s", async (_name, code) => {
    expect(await ruleIdsFor("worker/planted.ts", code)).toEqual([]);
  });
});
