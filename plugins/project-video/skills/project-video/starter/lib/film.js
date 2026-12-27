// Shared by every scene. The sheet leaves one scene and enters the next in the same place: both ends of the cut draw
// it with sheet(), so each scene renders alone and the cut does not show.
function sheet(element, place) {
  element.className = `sheet ${place}`;
  return element.getBoundingClientRect();
}

// Moves the sheet between two of its places. It ends on the exact box that the next scene starts from.
function moveSheet(tl, element, from, to, options, at) {
  const [a, b] = [sheet(element, from), sheet(element, to)];
  tl.fromTo(
    element,
    { x: a.x - b.x, y: a.y - b.y, width: a.width, height: a.height },
    { x: 0, y: 0, width: b.width, height: b.height, ...options },
    at,
  );
}
