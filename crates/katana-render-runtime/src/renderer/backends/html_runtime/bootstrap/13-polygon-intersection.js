const __krrRectPolygon = (rect) =>
  __krrRectHasCrossedEdges(rect)
    ? []
    : [
        { x: rect.left, y: rect.top },
        { x: rect.right, y: rect.top },
        { x: rect.right, y: rect.bottom },
        { x: rect.left, y: rect.bottom },
      ];
const __krrPolygonRect = (polygon) => {
  if (polygon.length === 0) return __krrEmptyIntersectionRect();
  const left = Math.min(...polygon.map((point) => point.x));
  const top = Math.min(...polygon.map((point) => point.y));
  const right = Math.max(...polygon.map((point) => point.x));
  const bottom = Math.max(...polygon.map((point) => point.y));
  return { x: left, y: top, width: right - left, height: bottom - top, top, right, bottom, left };
};
const __krrCross = (first, second, point) =>
  (second.x - first.x) * (point.y - first.y) - (second.y - first.y) * (point.x - first.x);
const __krrPolygonIsPoint = (polygon) =>
  polygon.length > 0 &&
  polygon.every((point) => point.x === polygon[0].x && point.y === polygon[0].y);
const __krrPointInPolygon = (point, polygon) => {
  if (polygon.length === 0) return false;
  let inside = false;
  for (let index = 0; index < polygon.length; index += 1) {
    const first = polygon[index];
    const second = polygon[(index + 1) % polygon.length];
    const cross = __krrCross(first, second, point);
    const withinSegment =
      cross === 0 &&
      point.x >= Math.min(first.x, second.x) &&
      point.x <= Math.max(first.x, second.x) &&
      point.y >= Math.min(first.y, second.y) &&
      point.y <= Math.max(first.y, second.y);
    if (withinSegment) return true;
    if (first.y > point.y !== second.y > point.y) {
      const intersectionX =
        first.x + ((second.x - first.x) * (point.y - first.y)) / (second.y - first.y);
      if (point.x < intersectionX) inside = !inside;
    }
  }
  return inside;
};
const __krrClipPolygonEdge = (input, first, second) => {
  const output = [];
  for (let pointIndex = 0; pointIndex < input.length; pointIndex += 1) {
    const previous = input[(pointIndex + input.length - 1) % input.length];
    const current = input[pointIndex];
    const previousInside = __krrCross(first, second, previous) >= 0;
    const currentInside = __krrCross(first, second, current) >= 0;
    if (currentInside !== previousInside) {
      const previousSide = __krrCross(first, second, previous);
      const currentSide = __krrCross(first, second, current);
      const ratio = previousSide / (previousSide - currentSide);
      output.push({
        x: previous.x + (current.x - previous.x) * ratio,
        y: previous.y + (current.y - previous.y) * ratio,
      });
    }
    if (currentInside) output.push(current);
  }
  return output;
};
const __krrPolygonIntersection = (subject, clip) => {
  if (subject.length === 0 || clip.length === 0) return [];
  if (__krrPolygonIsPoint(clip)) {
    return __krrPointInPolygon(clip[0], subject) ? [clip[0]] : [];
  }
  let output = subject;
  for (let index = 0; index < clip.length && output.length > 0; index += 1) {
    const first = clip[index];
    const second = clip[(index + 1) % clip.length];
    output = __krrClipPolygonEdge(output, first, second);
  }
  return output;
};
const __krrPolygonIntersectionActiveEdges = (subject, clip, activeEdge) => {
  let output = subject;
  for (let index = 0; index < clip.length && output.length > 0; index += 1) {
    if (!activeEdge(index)) continue;
    const edge = clip[index];
    const first = edge.first ?? edge;
    const second = edge.second ?? clip[(index + 1) % clip.length];
    if (first.x === second.x && first.y === second.y) return [];
    output = __krrClipPolygonEdge(output, first, second);
  }
  return output;
};
const __krrActivePolygonIntersection = (subject, clip) => {
  const activeAxes = clip.activeAxes;
  if (
    !Array.isArray(activeAxes) ||
    activeAxes.length !== 2 ||
    activeAxes.some((axis) => typeof axis !== "boolean")
  ) {
    return [];
  }
  if (!activeAxes[0] && !activeAxes[1]) return subject;
  if (activeAxes[0] && activeAxes[1])
    return __krrPolygonIntersection(subject, __krrRoundedClipPolygon(clip));
  const corners = __krrClipCorners(clip);
  const edgeDirection = (index) => {
    const first = corners[index];
    const second = corners[(index + 1) % corners.length];
    if (first.x !== second.x || first.y !== second.y) return { first, second };
    const referenceIndexes = index % 2 === 0 ? [1, 3] : [0, 2];
    const referenceIndex = referenceIndexes.find((candidate) => {
      const candidateFirst = corners[candidate];
      const candidateSecond = corners[(candidate + 1) % corners.length];
      return candidateFirst.x !== candidateSecond.x || candidateFirst.y !== candidateSecond.y;
    });
    if (referenceIndex === undefined) return null;
    const referenceFirst = corners[referenceIndex];
    const referenceSecond = corners[(referenceIndex + 1) % corners.length];
    const referenceX = referenceSecond.x - referenceFirst.x;
    const referenceY = referenceSecond.y - referenceFirst.y;
    const sign = index === 1 || index === 2 ? 1 : -1;
    return {
      first,
      second: {
        x: first.x - sign * referenceY,
        y: first.y + sign * referenceX,
      },
    };
  };
  const activeEdges = corners.map((_, index) => edgeDirection(index));
  if (
    activeEdges.some(
      (edge, index) => (index % 2 === 0 ? activeAxes[1] : activeAxes[0]) && edge === null,
    )
  ) {
    return [];
  }
  return __krrPolygonIntersectionActiveEdges(subject, activeEdges, (index) =>
    index % 2 === 0 ? activeAxes[1] : activeAxes[0],
  );
};
