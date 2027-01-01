import {
  isArrayLiteralExpression,
  isBinaryExpression,
  isClassDeclaration,
  isConditionalExpression,
  isElementAccessExpression,
  isExpressionWithTypeArguments,
  isFunctionDeclaration,
  isHeritageClause,
  isIdentifier,
  isNewExpression,
  isObjectLiteralExpression,
  isPropertyAccessExpression,
  isPropertyAssignment,
  isSpreadElement,
  isTypeOfExpression,
  isVariableDeclaration,
  isVariableDeclarationList,
  type Node,
  NodeFlags,
  SyntaxKind,
} from "typescript/ast";
import type { API } from "typescript/sync";

export function supportedDeclaration(node: Node) {
  return isFunctionDeclaration(node) || isVariableDeclaration(node) || isClassDeclaration(node);
}

function globalArrayInitializer(value: Node): boolean {
  const owner = value.parent;
  if (!owner || !isVariableDeclaration(owner) || owner.initializer !== value) return false;
  const list = owner.parent;
  return (
    !!list &&
    isVariableDeclarationList(list) &&
    (list.flags & NodeFlags.BlockScoped) === NodeFlags.Const &&
    list.parent?.parent?.kind === SyntaxKind.SourceFile
  );
}

// 配列分割前と同じく、初期化済みの定数表を別の定数表で実際に展開した箇所だけを読む。
// 分割代入のrest、関数呼び出しや遅延実行される式、変数経由の展開は対象にならない。
function constantTableRead(node: Node, declaration: Node): boolean {
  const spread = node.parent;
  if (
    !spread ||
    !isSpreadElement(spread) ||
    spread.expression !== node ||
    !isVariableDeclaration(declaration) ||
    !declaration.initializer ||
    !isArrayLiteralExpression(declaration.initializer) ||
    !globalArrayInitializer(declaration.initializer) ||
    declaration.end >= node.getStart()
  )
    return false;
  const table = spread.parent;
  if (!table || !isArrayLiteralExpression(table) || !table.elements.includes(spread)) return false;
  if (globalArrayInitializer(table)) return true;
  const field = table.parent;
  if (!field || !isPropertyAssignment(field) || field.initializer !== table) return false;
  const item = field.parent;
  const outer = item?.parent;
  return (
    !!item &&
    isObjectLiteralExpression(item) &&
    item.properties.includes(field) &&
    !!outer &&
    isArrayLiteralExpression(outer) &&
    outer.elements.includes(item) &&
    globalArrayInitializer(outer)
  );
}

function constantMapEntry(node: Node, pair: Node): boolean {
  if (
    !isArrayLiteralExpression(pair) ||
    pair.elements.length !== 2 ||
    pair.elements[1] !== node ||
    pair.elements[0]?.kind !== SyntaxKind.StringLiteral
  )
    return false;
  const table = pair.parent;
  if (!table || !isArrayLiteralExpression(table) || !table.elements.includes(pair)) return false;
  const call = table.parent;
  return (
    !!call &&
    isNewExpression(call) &&
    isIdentifier(call.expression) &&
    call.expression.text === "Map" &&
    call.arguments?.length === 1 &&
    call.arguments[0] === table &&
    globalArrayInitializer(call)
  );
}

function heritageRead(node: Node, parent: Node): boolean {
  if (!isExpressionWithTypeArguments(parent)) return false;
  const clause = parent.parent;
  if (
    parent.expression === node &&
    !parent.typeArguments &&
    clause &&
    isHeritageClause(clause) &&
    clause.token === SyntaxKind.ExtendsKeyword &&
    clause.types.length === 1 &&
    clause.types[0] === parent &&
    clause.parent &&
    isClassDeclaration(clause.parent)
  )
    return true;
  throw new Error("unbounded class heritage read");
}

function boundedExpressionRead(node: Node, parent: Node): boolean | undefined {
  if (isTypeOfExpression(parent)) return parent.expression === node;
  if (heritageRead(node, parent)) return true;
  if (isArrayLiteralExpression(parent)) {
    if (constantMapEntry(node, parent)) return true;
    const owner = parent.parent,
      list = owner?.parent;
    // 配列はdestructuringの書込み先にもなるため、実consumerのconst初期値だけを認める。
    if (
      !parent.elements.some((element) => element === node) ||
      !owner ||
      !isVariableDeclaration(owner) ||
      owner.initializer !== parent ||
      !list ||
      !isVariableDeclarationList(list) ||
      (list.flags & NodeFlags.BlockScoped) !== NodeFlags.Const
    )
      throw new Error("unbounded array value shape");
    return true;
  }
  // property書込みでもreceiver/indexのbinding自体は読み出す。property名はbinding readにしない。
  if (isPropertyAccessExpression(parent)) return parent.expression === node;
  if (isElementAccessExpression(parent))
    return parent.expression === node || parent.argumentExpression === node;
  if (isNewExpression(parent))
    return (
      parent.expression === node || parent.arguments?.some((argument) => argument === node) === true
    );
  if (isConditionalExpression(parent))
    return parent.condition === node || parent.whenTrue === node || parent.whenFalse === node;
  return undefined;
}

function isAssignmentTarget(node: Node, parent: Node): boolean {
  return (
    isBinaryExpression(parent) &&
    parent.left === node &&
    parent.operatorToken.kind >= SyntaxKind.FirstAssignment &&
    parent.operatorToken.kind <= SyntaxKind.LastAssignment
  );
}

export function isRead(
  node: Node,
  symbolId: number,
  project: NonNullable<ReturnType<ReturnType<API["createSnapshot"]>["getConfiguredProject"]>>,
) {
  const parent = node.parent;
  if (!parent) throw new Error("missing semantic reference parent");
  if (supportedDeclaration(parent) && parent.name === node) return false;
  for (let owner: Node | undefined = parent; owner; owner = owner.parent)
    if (
      supportedDeclaration(owner) &&
      owner.name &&
      project.checker.getSymbolAtLocation(owner.name)?.id === symbolId
    )
      return false;
  if (isAssignmentTarget(node, parent)) return false;
  if (isSpreadElement(parent)) {
    const target = project.checker.getSymbolAtLocation(node)?.valueDeclaration?.resolve();
    if (!target || !constantTableRead(node, target)) throw new Error("unbounded spread read");
    return true;
  }
  return expressionAccess(node, parent);
}

function expressionAccess(node: Node, parent: Node): boolean {
  const expressionRead = boundedExpressionRead(node, parent);
  if (expressionRead !== undefined) {
    if (!expressionRead) throw new Error("non-value semantic expression reference");
    return true;
  }
  // 未評価の式を使用証明へ昇格させず、現在のKRR consumer形だけを許可する。
  const known = [
    SyntaxKind.CallExpression,
    SyntaxKind.PropertyAssignment,
    SyntaxKind.ReturnStatement,
    SyntaxKind.VariableDeclaration,
    SyntaxKind.BinaryExpression,
  ];
  if (!known.includes(parent.kind)) throw new Error("unbounded semantic read shape");
  return true;
}
