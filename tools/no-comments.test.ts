import { ESLint } from "eslint";
import { describe, expect, it } from "vitest";

const mainPass = new ESLint();
const noCommentsPass = new ESLint({
  overrideConfigFile: "eslint.no-comments.config.js",
});

const errorsFrom = async (eslint: ESLint, filePath: string, code: string) => {
  const [result] = await eslint.lintText(code, { filePath });
  return (result?.messages ?? []).filter((message) => message.severity === 2);
};

const noCommentsLines = async (filePath: string, code: string) =>
  (await errorsFrom(noCommentsPass, filePath, code))
    .filter((message) => message.ruleId === "local/no-comments")
    .map((message) => message.line);

const gateErrors = async (filePath: string, code: string) => [
  ...(await errorsFrom(mainPass, filePath, code)),
  ...(await errorsFrom(noCommentsPass, filePath, code)),
];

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
    expect(await noCommentsLines("worker/planted.ts", code)).not.toEqual([]);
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
    expect(await gateErrors("worker/planted.ts", code)).toEqual([]);
  });
});

describe("inline configuration cannot switch local/no-comments off", () => {
  it.each([
    [
      "a bare eslint-disable",
      "/* eslint-disable */\n// narration\nexport const total: any = 1;\n",
    ],
    [
      "an eslint-disable of the rule without a reason",
      "/* eslint-disable local/no-comments */\n// narration\nexport const total = 1;\n",
    ],
    [
      "an eslint-disable of the rule with a reason",
      "/* eslint-disable local/no-comments -- a reason */\n// narration\nexport const total = 1;\n",
    ],
    [
      "an inline config turning the rule off",
      '/* eslint local/no-comments: "off" */\n// narration\nexport const total = 1;\n',
    ],
    [
      "an eslint-disable-next-line above a narration line",
      "// eslint-disable-next-line local/no-comments -- a reason\n// narration\nexport const total = 1;\n",
    ],
  ])(
    "reports the directive and the narration under %s",
    async (_name, code) => {
      expect(await noCommentsLines("worker/planted.ts", code)).toEqual([1, 2]);
    },
  );

  it.each([
    [
      "a bare eslint-disable",
      "/* eslint-disable */\nexport const total = 1;\n",
    ],
    [
      "an unused eslint-disable-next-line",
      "// eslint-disable-next-line @typescript-eslint/no-explicit-any -- a reason\nexport const total = 1;\n",
    ],
    [
      "an eslint-disable of local/no-comments",
      "/* eslint-disable local/no-comments -- a reason */\nexport const total = 1;\n",
    ],
  ])(
    "fails the main pass on %s that suppresses nothing",
    async (_name, code) => {
      const messages = await errorsFrom(mainPass, "worker/planted.ts", code);

      expect(messages.map((message) => message.message)).toEqual([
        expect.stringMatching(/^Unused eslint-disable directive/),
      ]);
    },
  );
});
