import { parseSync } from "@swc/core";
import MagicString from "magic-string";
import { astObject, astSpan, browserAstNodes } from "./runtime-unused-origin-browser-program";
import { compilerExpression } from "./runtime-unused-origin-compiler-expression";
export function callbackTypeRemovals(
  callback: Record<string, unknown>,
  offset: (at: number) => number,
) {
  const ranges = browserAstNodes(callback)
    .flatMap(({ node: type }) => {
      if (type.type === "TsTypeAnnotation" || type.type === "TsTypeParameterInstantiation") {
        const range = astSpan.parse(type.span);
        return [{ start: offset(range.start), end: offset(range.end) }];
      }
      if (type.type === "TsAsExpression") {
        const expression = astObject.parse(type.expression);
        return [
          {
            start: offset(astSpan.parse(expression.span).end),
            end: offset(astSpan.parse(type.span).end),
          },
        ];
      }
      return [];
    })
    .sort((a, b) => a.start - b.start || b.end - a.end);
  return removeNestedCallbackTypeRanges(ranges);
}
function removeNestedCallbackTypeRanges(
  ranges: readonly { start: number; end: number }[],
): { start: number; end: number }[] {
  return ranges.filter(
    (range, index) =>
      !ranges.some(
        (outer, outerIndex) =>
          index !== outerIndex &&
          outer.start <= range.start &&
          outer.end >= range.end &&
          (outer.start < range.start || outer.end > range.end),
      ),
  );
}
export function eraseCallbackTypes(
  code: string,
  start: number,
  end: number,
  removals: readonly { start: number; end: number }[],
) {
  const emitted = new MagicString(code);
  emitted.remove(0, start).remove(end, code.length);
  let previous = start;
  for (const range of removals) {
    if (range.start < previous || range.end > end)
      throw new Error("overlapping/unknown callback type erasure");
    emitted.remove(range.start, range.end);
    previous = range.end;
  }
  if (
    compilerExpression(`(${code.slice(start, end)});`) !==
    compilerExpression(`(${emitted.toString()});`)
  )
    throw new Error("callback runtime AST changed");
  parseSync(`(${emitted.toString()});`, { syntax: "ecmascript" });
  return compilerExpression(`(${emitted.toString()});`);
}
