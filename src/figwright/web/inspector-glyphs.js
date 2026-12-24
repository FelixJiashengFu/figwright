/* Icons for the text settings in the inspector, on the same grid and with the same stroke as icons.svg. */

const PATHS = {
  left: 'M4 6h16M4 12h10M4 18h13',
  center: 'M4 6h16M7 12h10M5.5 18h13',
  right: 'M4 6h16M10 12h10M7 18h13',
  top: 'M4 4.5h16M12 19.5v-11M8.500 12l3.5-3.5 3.5 3.5',
  middle: 'M4 12h16M12 3v5.5M9.500 6l2.5 2.5L14.5 6M12 21v-5.5M9.500 18l2.5-2.5 2.5 2.5',
  bottom: 'M4 19.5h16M12 4.5v11M8.500 12l3.500 3.500 3.500-3.500',
  bold: 'M7.500 5h5a3.500 3.500 0 0 1 0 7h-5zM7.500 12h6a3.500 3.500 0 0 1 0 7h-6z',
  italic: 'M10 5h7.500M6.500 19H14M14 5l-4 14',
  unrotate: 'M5 4.500V10h5.500M5.400 9.700a7.500 7.500 0 1 1-.6 4.300',
};

export function glyph(name) {
  return `<svg class="ui-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="${PATHS[name]}"/></svg>`;
}
