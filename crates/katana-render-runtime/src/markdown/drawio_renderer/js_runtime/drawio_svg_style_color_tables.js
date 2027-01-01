const KATANA_DRAWIO_EXTRA_LIGHT_TO_DARK_COLOR_ENTRIES = [
  ...KATANA_DRAWIO_EXTRA_LIGHT_TO_DARK_COLOR_ENTRIES_CORE,
  ...KATANA_DRAWIO_EXTRA_LIGHT_TO_DARK_COLOR_ENTRIES_THEME,
  ...KATANA_DRAWIO_EXTRA_LIGHT_TO_DARK_COLOR_ENTRIES_GRAY,
];

KATANA_DRAWIO_EXTRA_LIGHT_TO_DARK_COLOR_ENTRIES.forEach((entry) => {
  KATANA_DRAWIO_DARK_COLOR_BY_LIGHT_COLOR.set(entry[0], entry[1]);
});

KATANA_DRAWIO_DARK_CONTEXT_COLOR.set("stop|stop-color|#ffffff", "#121212");

const KATANA_DRAWIO_SIMPLE_DIAGRAM_DARK_COLOR = new Map([
  ["ellipse|fill|#ffffff", "#121212"],
  ["ellipse|fill|white", "#121212"],
  ["path|fill|#ffffff", "#121212"],
  ["path|fill|white", "#121212"],
]);

const KATANA_DRAWIO_DARK_TEXT_COLOR_BY_LIGHT_COLOR = new Map([
  ["default", "#ffffff"],
  ["#000000", "#ffffff"],
  ["rgb(0, 0, 0)", "rgb(255, 255, 255)"],
  ["#ffffff", "#121212"],
  ["rgb(255, 255, 255)", "rgb(18, 18, 18)"],
  ["#121212", "#ffffff"],
  ["rgb(18, 18, 18)", "rgb(255, 255, 255)"],
  ["#333333", "#c1c1c1"],
  ["rgb(51, 51, 51)", "rgb(193, 193, 193)"],
  ["#660000", "#ffc4c4"],
  ["rgb(102, 0, 0)", "rgb(255, 196, 196)"],
  ["#0d5b9d", "#70b3ec"],
  ["rgb(13, 91, 157)", "rgb(112, 179, 236)"],
  ["#232f3e", "#bdc7d4"],
  ["rgb(35, 47, 62)", "rgb(189, 199, 212)"],
  ["#23497d", "#bdd7ff"],
  ["rgb(35, 73, 125)", "rgb(189, 215, 255)"],
  ["#23445d", "#a0bcd2"],
  ["rgb(35, 68, 93)", "rgb(160, 188, 210)"],
  ["#505863", "#9ca3ac"],
  ["rgb(80, 88, 99)", "rgb(156, 163, 172)"],
  ["#742b21", "#eeafa6"],
  ["rgb(116, 43, 33)", "rgb(238, 175, 166)"],
  ["#3333ff", "#a8a8ff"],
  ["rgb(51, 51, 255)", "rgb(168, 168, 255)"],
  ["#4286c5", "#518bc1"],
  ["rgb(66, 134, 197)", "rgb(81, 139, 193)"],
  ["#647687", "#7d8c9b"],
  ["#6d8764", "#718769"],
  ["#a0522d", "#d28f70"],
  ["#76608a", "#a18eb3"],
  ["#e51400", "#ff9281"],
  ["#567199", "#7a91b3"],
  ["#bd5652", "#d67e7a"],
  ["#78a65f", "#50783b"],
  ["#bd8653", "#9b6c40"],
  ["#7f00ff", "#ff9fff"],
  ["rgb(127, 0, 255)", "rgb(255, 159, 255)"],
  ["#cc6600", "#d47d25"],
  ["rgb(204, 102, 0)", "rgb(212, 125, 37)"],
]);

const KATANA_DRAWIO_TEXT_COLOR_BY_THEME = [new Map(), KATANA_DRAWIO_DARK_TEXT_COLOR_BY_LIGHT_COLOR];
