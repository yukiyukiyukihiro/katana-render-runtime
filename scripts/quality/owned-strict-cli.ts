import {
  astObject,
  browserAstNodes,
  pageIdentifier,
} from "../runtime-bundles/runtime-unused-origin";
import { strictInputOsImport } from "./owned-strict-bindings";
import { strictCliHelpReceiver, strictCliParserExportVerified } from "./owned-strict-entry";
import { strictCliArgvBindingVerified } from "./owned-strict-options";
import { strictCliResultOwnershipVerified } from "./owned-strict-result";
import { strictInputGlobalUsesVerified } from "./owned-strict-uses";

export function strictCliInputReceiversVerified(
  module: Record<string, unknown>,
  call: Record<string, unknown>,
): boolean {
  const nodes = browserAstNodes(module);
  const imported = strictInputOsImport(nodes);
  if (!imported) return false;
  const osBinding = pageIdentifier.parse(imported);
  const receivers = browserAstNodes(call).filter(
    ({ node }) => node.type === "Identifier" && ["os", "process"].includes(String(node.value)),
  );
  if (
    receivers.length !== 3 ||
    !receivers.every(({ node }) => {
      const receiver = pageIdentifier.parse(node);
      return receiver.value === "process"
        ? receiver.ctxt === 1
        : receiver.ctxt === osBinding.ctxt && receiver.value === osBinding.value;
    })
  )
    return false;
  const parser = nodes.filter(
    ({ node }) =>
      node.type === "VariableDeclarator" && astObject.parse(node.id).value === "CliOptions",
  );
  if (parser.length !== 1 || !parser[0]) return false;
  const methods = browserAstNodes(parser[0].node.init);
  const owners = methods.filter(
    ({ node, method }) => node.type === "MethodProperty" && method === "parse",
  );
  if (
    owners.length !== 1 ||
    !owners[0] ||
    !strictCliArgvBindingVerified(owners[0].node, call) ||
    !strictCliResultOwnershipVerified(module, owners[0].node)
  )
    return false;
  const helpProcess = strictCliHelpReceiver(methods);
  if (!helpProcess || !strictCliParserExportVerified(module, parser[0].node)) return false;
  return strictInputGlobalUsesVerified(nodes, [
    imported,
    ...receivers.map(({ node }) => node),
    helpProcess,
  ]);
}
