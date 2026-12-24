/* What the icons are called. The server's list has the Chinese names; here are
 * the English ones that are more than the icon's own id with a capital letter. */

import { state } from './core/state.js';
import { getLang } from './i18n.js';

const ENGLISH = {
  cells: 'Group of cells', dna: 'DNA', membrane: 'Cell membrane', tcell: 'T cell', fish: 'Zebrafish', human: 'Participant', users: 'Group of people',
  drop: 'Droplet', pill: 'Drug', petri: 'Petri dish', tube: 'Centrifuge tube', flask: 'Conical flask', plate: 'Well plate', gel: 'Electrophoresis gel',
  benzene: 'Benzene ring', lightning: 'Energy', peak: 'Spectrum', chart: 'Bar chart', linechart: 'Line chart', scatter: 'Scatter plot',
  neuralnet: 'Neural network', gear: 'Processing', lightbulb: 'Idea', magnifier: 'Search', scale: 'Balance', check: 'Check mark', cross: 'Cross mark',
  plus: 'Plus sign', minus: 'Minus sign', question: 'Question mark',
};

/** The name of an icon in the interface language. */
export function iconLabel(id = 'target') {
  if (getLang() === 'zh') return state.icons?.meta?.[id]?.zh || id;
  return ENGLISH[id] || id.charAt(0).toUpperCase() + id.slice(1);
}
