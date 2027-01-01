import { CliOptions } from "./diagram-update-cli-options";
import { MermaidDiagramUpdate } from "./diagram-update-mermaid";

export { MermaidDiagramUpdate } from "./diagram-update-mermaid";

if (import.meta.main)
  new MermaidDiagramUpdate(CliOptions.parse(process.argv.slice(2))).run().catch((error: Error) => {
    console.error(error.message);
    process.exit(1);
  });
