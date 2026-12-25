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

describe("the keep list matches whole forms only", () => {
  it.each([
    [
      "documentation host without a page",
      "// slow, rewrite later https://developer.mozilla.org/\nexport const total = 1;\n",
    ],
    [
      "listed host inside an unlisted URL",
      "// see https://example.com/?u=https://docs.python.org/3/\nexport const total = 1;\n",
    ],
    [
      "listed host not at a token start",
      "// see(https://docs.python.org/3/library/)\nexport const total = 1;\n",
    ],
    [
      "another repository's issue",
      "// TODO fix later https://github.com/someone/else/issues/1\nexport const total = 1;\n",
    ],
    [
      "licence after code",
      "export const total = 1;\n// Copyright 2026 Kane Nguyen\n",
    ],
    [
      "Copyright as a word",
      "// Copyright aside, this loop is slow\nexport const total = 1;\n",
    ],
    [
      "eslint-enable with narration",
      "// eslint-enable the loop below is slow\nexport const total = 1;\n",
    ],
    [
      "eslint-enable with a description and no rule",
      "// eslint-enable -- narration\nexport const total = 1;\n",
    ],
    [
      "triple-slash narration",
      "/// <reference this loop is slow\nexport const total = 1;\n",
    ],
    [
      "triple-slash reference after code",
      'export const total = 1;\n/// <reference types="vite/client" />\n',
    ],
    ["doc comment before export {}", "/** narration */\nexport {};\n"],
    [
      "doc comment before a re-export",
      '/** narration */\nexport { total } from "./total.ts";\n',
    ],
  ])("rejects a %s", async (_name, code) => {
    expect(await noCommentsLines("worker/planted.ts", code)).not.toEqual([]);
  });

  it("rejects a doc comment on an export in a test file", async () => {
    const code = "/** narration */\nexport const total = 1;\n";

    expect(await noCommentsLines("worker/planted.test.ts", code)).toEqual([1]);
  });

  it.each([
    [
      "multi-line licence block",
      "/*\n * Copyright 2026 Kane Nguyen\n * SPDX-License-Identifier: MIT\n */\nexport const total = 1;\n",
    ],
    [
      "triple-slash reference",
      '/// <reference types="vite/client" />\nexport const total = 1;\n',
    ],
    [
      "block suppression with its eslint-enable",
      "/* eslint-disable @typescript-eslint/no-explicit-any -- the vendor callback is untyped */\nexport const parse = (input: any) => input;\n/* eslint-enable @typescript-eslint/no-explicit-any */\n",
    ],
    [
      "ts-expect-error with a reason",
      "// @ts-expect-error the vendor type omits this field\nexport const total: number = 'one';\n",
    ],
    [
      "doc comment on a default export",
      "/** The Worker. */\nexport default { total: 1 };\n",
    ],
  ])("accepts a %s", async (_name, code) => {
    expect(await gateErrors("worker/planted.ts", code)).toEqual([]);
  });
});

describe("file types", () => {
  it.each([
    ["site/src/planted.jsx", "// narration\nexport const total = 1;\n"],
    ["site/src/planted.jsx", "export const view = <p>{/* narration */}</p>;\n"],
    ["site/src/planted.tsx", "export const view = <p>{/* narration */}</p>;\n"],
  ])("rejects a comment in %s", async (filePath, code) => {
    expect(await noCommentsLines(filePath, code)).toEqual([1]);
  });
});
