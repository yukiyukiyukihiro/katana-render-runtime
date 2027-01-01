import type { HeadingState } from "./split_markdown_fixtures_factory";

type HeadingApplier = (heading: HeadingState, title: string) => HeadingState;
export class HeadingLine {
  private constructor(
    private level: number,
    private title: string,
  ) {}

  static from(line: string): HeadingLine {
    const heading = [HeadingLine.level2(line), HeadingLine.level3(line)]
      .filter((heading) => heading.isMatched())
      .concat([HeadingLine.keep()])
      .at(0);
    if (heading === undefined) {
      throw new Error("Mermaid heading line is missing");
    }
    return heading;
  }

  private static level2(line: string): HeadingLine {
    return new HeadingLine(2, line.match(/^##\s+(.+)$/)?.[1]?.trim() ?? "");
  }

  private static level3(line: string): HeadingLine {
    return new HeadingLine(3, line.match(/^###\s+(.+)$/)?.[1]?.trim() ?? "");
  }

  private static keep(): HeadingLine {
    return new HeadingLine(0, "");
  }

  private isMatched(): boolean {
    return this.title.length > 0;
  }

  apply(heading: HeadingState): HeadingState {
    return HeadingLine.applier(this.level)(heading, this.title);
  }

  private static appliers(): HeadingApplier[] {
    return [
      HeadingLine.keepHeading,
      HeadingLine.keepHeading,
      HeadingLine.applyLevel2,
      HeadingLine.applyLevel3,
    ];
  }

  private static applier(level: number): HeadingApplier {
    const applier = HeadingLine.appliers().at(level);
    if (applier === undefined) {
      throw new Error(`Mermaid heading applier is missing: ${level}`);
    }
    return applier;
  }

  private static keepHeading(heading: HeadingState, _title: string): HeadingState {
    return heading;
  }

  private static applyLevel2(heading: HeadingState, title: string): HeadingState {
    return {
      level2Index: heading.level2Index + 1,
      level3Index: 0,
      level2Title: title,
      level3Title: "",
    };
  }

  private static applyLevel3(heading: HeadingState, title: string): HeadingState {
    return {
      ...heading,
      level3Index: heading.level3Index + 1,
      level3Title: title,
    };
  }
}
