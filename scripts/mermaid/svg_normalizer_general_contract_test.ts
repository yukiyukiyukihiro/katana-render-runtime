import { registerBlockNormalizationPreservesLiteral } from "./svg-normalizer-general-contract-cases-block-normalization-preserves-literal";
import { registerInnerHtmlSerializesOwn } from "./svg-normalizer-general-contract-cases-inner-html-serializes-own";
import { registerSequenceReviewNormalizationPreserves } from "./svg-normalizer-general-contract-cases-sequence-review-normalization-preserves";

registerSequenceReviewNormalizationPreserves();
registerInnerHtmlSerializesOwn();
registerBlockNormalizationPreservesLiteral();
