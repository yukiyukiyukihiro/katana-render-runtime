import type { MarkdownMermaidFixture } from "./split_markdown_fixtures_core";
import {
  type HeadingState,
  MarkdownMermaidFixtureFactory,
} from "./split_markdown_fixtures_factory";
import { HeadingLine } from "./split-markdown-fixtures-scanner-heading-line";
import {
  FenceLine,
  MermaidFenceBlock,
} from "./split-markdown-fixtures-scanner-mermaid-fence-block";

type ScannerLineHandler = (
  scanner: MarkdownMermaidScanner,
  lines: string[],
  index: number,
  line: string,
) => void;
type FenceHandler = (scanner: MarkdownMermaidScanner, lines: string[], index: number) => void;
export class MarkdownMermaidScanner {
  private fixtures: MarkdownMermaidFixture[] = [];
  private skipUntilIndex = -1;
  private heading: HeadingState = {
    level2Index: 0,
    level3Index: 0,
    level2Title: "",
    level3Title: "",
  };

  constructor(private markdown: string) {}

  scan(): MarkdownMermaidFixture[] {
    this.markdown.split(/\r?\n/).forEach((line, index, lines) => {
      this.scanLine(lines, index, line);
    });
    return this.fixtures;
  }

  private scanLine(lines: string[], index: number, line: string) {
    MarkdownMermaidScanner.lineHandler(index <= this.skipUntilIndex)(this, lines, index, line);
  }

  private static lineHandlers(): ScannerLineHandler[] {
    return [MarkdownMermaidScanner.scanActiveLine, MarkdownMermaidScanner.skipLine];
  }

  private static lineHandler(isSkipped: boolean): ScannerLineHandler {
    const handler = MarkdownMermaidScanner.lineHandlers().at(Number(isSkipped));
    if (handler === undefined) {
      throw new Error("Mermaid scanner line handler is missing");
    }
    return handler;
  }

  private static scanActiveLine(
    scanner: MarkdownMermaidScanner,
    lines: string[],
    index: number,
    line: string,
  ) {
    scanner.updateHeading(line);
    scanner.scanFenceLine(lines, index, line);
  }

  private static skipLine(
    _scanner: MarkdownMermaidScanner,
    _lines: string[],
    _index: number,
    _line: string,
  ) {}

  private scanFenceLine(lines: string[], index: number, line: string) {
    MarkdownMermaidScanner.fenceHandler(FenceLine.isStart(line))(this, lines, index);
  }

  private static fenceHandlers(): FenceHandler[] {
    return [MarkdownMermaidScanner.keepLine, MarkdownMermaidScanner.pushFenceBlock];
  }

  private static fenceHandler(isStart: boolean): FenceHandler {
    const handler = MarkdownMermaidScanner.fenceHandlers().at(Number(isStart));
    if (handler === undefined) {
      throw new Error("Mermaid scanner fence handler is missing");
    }
    return handler;
  }

  private static keepLine(_scanner: MarkdownMermaidScanner, _lines: string[], _index: number) {}

  private static pushFenceBlock(scanner: MarkdownMermaidScanner, lines: string[], index: number) {
    const block = MermaidFenceBlock.read(lines, index);
    scanner.fixtures.push(MarkdownMermaidFixtureFactory.from(scanner.heading, block.source));
    scanner.skipUntilIndex = block.endIndex;
  }

  private updateHeading(line: string) {
    this.heading = HeadingLine.from(line).apply(this.heading);
  }
}
