import type { AST, Rule, SourceCode } from "eslint";
import keptComments from "./kept-comments.json" with { type: "json" };

type Comment = ReturnType<SourceCode["getAllComments"]>[number];

const licencePatterns = keptComments.licencePatterns.map(
  (pattern) => new RegExp(pattern),
);
const ruleNames = String.raw`[@\w][\w@/-]*(?:\s*,\s*[@\w][\w@/-]*)*`;
const disableWithReason = new RegExp(
  String.raw`^\s*eslint-disable(?:-next-line|-line)?\s+(${ruleNames})\s+--\s+\S`,
);
const enableOfRules = new RegExp(
  String.raw`^\s*eslint-enable\s+(${ruleNames})\s*$`,
);
const expectErrorWithReason = /^\s*@ts-expect-error\s+\S/;
const tripleSlashReference =
  /^\/\s*<reference\s+(?:path|types|lib|no-default-lib)="[^"]+"\s*\/>\s*$/;
const testFile = /\.(?:test|spec)\.[cm]?[jt]sx?$/;

const hasKeptLink = (text: string) =>
  text
    .split(/\s+/)
    .some((token) =>
      keptComments.linkPrefixes.some(
        (prefix) => token.startsWith(prefix) && token.length > prefix.length,
      ),
    );

const isJustifiedDirective = (text: string) => {
  const rules = (disableWithReason.exec(text) ?? enableOfRules.exec(text))?.[1];
  return (
    rules !== undefined && !rules.split(/\s*,\s*/).includes("local/no-comments")
  );
};

const rule: Rule.RuleModule = {
  meta: {
    type: "suggestion",
    docs: {
      description:
        "Disallow code comments except the kept kinds listed in AGENTS.md",
    },
    messages: {
      forbidden:
        "Remove this comment and let names, types and structure say it. AGENTS.md lists the comments that may stay.",
    },
    schema: [],
  },
  create(context) {
    const { sourceCode } = context;
    const inTestFile = testFile.test(context.filename);

    const documentsExport = (comment: Comment) => {
      const next = sourceCode.getTokenAfter(comment, { includeComments: true });
      if (next?.value !== "export") {
        return false;
      }
      const node = sourceCode.getNodeByRangeIndex((next as AST.Token).range[0]);
      return (
        node?.type === "ExportDefaultDeclaration" ||
        (node?.type === "ExportNamedDeclaration" && node.declaration !== null)
      );
    };

    const isKept = (comment: Comment) => {
      const leading = sourceCode.getTokenBefore(comment) === null;
      const text = comment.value.replace(/^[\s*!]+/, "");

      return (
        (leading && licencePatterns.some((pattern) => pattern.test(text))) ||
        hasKeptLink(comment.value) ||
        isJustifiedDirective(comment.value) ||
        (comment.type === "Line" &&
          expectErrorWithReason.test(comment.value)) ||
        (leading &&
          comment.type === "Line" &&
          tripleSlashReference.test(comment.value)) ||
        (comment.type === "Block" &&
          comment.value.startsWith("*") &&
          !inTestFile &&
          documentsExport(comment))
      );
    };

    return {
      Program() {
        for (const comment of sourceCode.getAllComments()) {
          if (!isKept(comment)) {
            context.report({
              loc: sourceCode.getLoc(comment),
              messageId: "forbidden",
            });
          }
        }
      },
    };
  },
};

export default rule;
