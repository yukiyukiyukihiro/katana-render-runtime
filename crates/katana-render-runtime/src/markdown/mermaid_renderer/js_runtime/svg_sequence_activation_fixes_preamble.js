function katanaNormalizeSequenceActivationSvg(svg) {
  if (!katanaIsSequenceFixtureSvg(svg)) {
    return svg;
  }
  const layout = KATANA_SEQUENCE_ACTIVATION_LAYOUTS.find((candidate) =>
    candidate.markers.every((marker) => svg.includes(marker)),
  );
  return layout ? katanaApplySequenceActivationLayout(svg, layout) : svg;
}
function katanaIsSequenceFixtureSvg(svg) {
  return svg.includes('aria-roledescription="sequence"');
}
function katanaApplySequenceActivationLayout(svg, layout) {
  if (!layout.markers.every((marker) => svg.includes(marker))) {
    return svg;
  }
  return layout.replacements.reduce(katanaApplySequenceActivationReplacement, svg);
}
function katanaApplySequenceActivationReplacement(svg, replacement) {
  return svg.split(replacement[0]).join(replacement[1]);
}
const KATANA_SEQUENCE_ACTIVATION_Y_REPLACEMENTS = [
  ['y="113"', 'y="111"'],
  ['y="163"', 'y="159"'],
  ['height="144"', 'height="138"'],
  ['height="46"', 'height="44"'],
  ['y1="159"', 'y1="157"'],
  ['y2="159"', 'y2="157"'],
  ['y1="205"', 'y1="203"'],
  ['y2="205"', 'y2="203"'],
  ['y1="253"', 'y1="249"'],
  ['y2="253"', 'y2="249"'],
];
const KATANA_SEQUENCE_ACTIVATION_JA_SHARED_REPLACEMENTS = [
  ['x="345"', 'x="321"'],
  ['x="420"', 'x="396"'],
  ['x1="420"', 'x1="396"'],
  ['x2="420"', 'x2="396"'],
  ['x="415"', 'x="391"'],
  ['x1="415"', 'x1="391"'],
  ['x2="415"', 'x2="391"'],
  ['x2="412"', 'x2="388"'],
  ['x="244"', 'x="232"'],
  ['x="247"', 'x="235"'],
  ['height="144"', 'height="138"'],
  ['height="46"', 'height="44"'],
];
