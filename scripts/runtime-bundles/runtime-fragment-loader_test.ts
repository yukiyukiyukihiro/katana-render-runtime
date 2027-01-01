import { registerDistinctMalformedUtf8Physical } from "./runtime-fragment-loader-cases-distinct-malformed-utf8-physical";
import { registerNonAsciiRetainedRaw } from "./runtime-fragment-loader-cases-non-ascii-retained-raw";

registerNonAsciiRetainedRaw();
registerDistinctMalformedUtf8Physical();
