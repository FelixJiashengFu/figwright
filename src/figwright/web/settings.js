/* Settings: which model does what, provider keys, and the locked house style. */

import { api } from './core/api.js';
import { el, fail, fieldGroup, labeledField, toast } from './core/dom.js';
import { EVENTS, on } from './core/events.js';
import { state } from './core/state.js';
import { getLang, t } from './i18n.js';

const zh = () => getLang() === 'zh';

async function save(patch) {
  state.config = await api.send('/api/config', patch, 'PUT');
  draw();
}

function drawRoles() {
  const box = document.getElementById('roles');
  box.replaceChildren();
  for (const role of ['text', 'vision', 'image']) {
    const cur = state.config.roles[role] || {};
    const roleLabel = t(`role.${role}`);
    const sel = el('select', { 'aria-label': t('role.provider', { role: roleLabel }) });
    sel.append(el('option', { value: '', text: t('provider.none'), selected: !cur.provider }));
    for (const p of state.config.providers) {
      if (!p.roles.includes(role)) continue;
      sel.append(el('option', { value: p.id, text: p.label[getLang()] || p.label.zh, selected: p.id === cur.provider }));
    }
    const model = el('input', {
      type: 'text',
      value: cur.model || '',
      placeholder: t('provider.model'),
      list: `models-${role}`,
      'aria-label': t('role.model', { role: roleLabel }),
    });
    const datalist = el('datalist', { id: `models-${role}` });
    const commit = () => save({ roles: { [role]: { provider: sel.value, model: model.value.trim() } } }).catch(fail);
    sel.addEventListener('change', commit);
    model.addEventListener('change', commit);
    const list = el('button', {
      text: t('provider.list'),
      onclick: async () => {
        if (!sel.value) return;
        try {
          const out = await api.send('/api/config/models', { provider: sel.value });
          datalist.replaceChildren();
          for (const m of out.models || []) datalist.append(el('option', { value: m }));
          toast(out.models && out.models.length
            ? (zh() ? `已列出 ${out.models.length} 个模型，点击输入框选择。` : `${out.models.length} ${out.models.length === 1 ? 'model' : 'models'} listed. Click the box to choose.`)
            : (zh() ? '这个接口没有返回模型列表，请手动填写模型名称。' : 'This provider did not list any models. Type the name of one.'));
        } catch (err) { fail(err); }
      },
    });
    const test = el('button', {
      text: t('provider.test'),
      onclick: async () => {
        if (!sel.value) return;
        try {
          const out = await api.send('/api/config/test', { provider: sel.value, model: model.value.trim() });
          toast(out.ok ? (zh() ? `连接正常：${out.model}${out.seconds ? ` · ${out.seconds} s` : ''}` : `Working: ${out.model}${out.seconds ? ` in ${out.seconds} s` : ''}`) : out.message, !out.ok);
        } catch (err) { fail(err); }
      },
    });
    box.append(el('div', { class: 'role' }, [
      fieldGroup(roleLabel, [sel, model, datalist, list, test], { idPrefix: `role-${role}` }),
      el('p', { class: 'note', text: t(`role.${role}.hint`) }),
    ]));
  }
}

function drawProviders() {
  const box = document.getElementById('providers');
  box.replaceChildren();
  const isReady = (p) => Boolean(p.key_set || p.base_url_overridden);
  const providers = [...state.config.providers]
    .filter((p) => p.id !== 'mock')
    .sort((a, b) => Number(isReady(b)) - Number(isReady(a)));
  for (const p of providers) {
    const configured = isReady(p);
    const row = el('div', { class: 'provider-card', 'data-configured': configured ? 'true' : 'false' });
    const providerName = p.label[getLang()] || p.label.zh;
    const statusChip = configured
      ? el('span', { class: 'provider-badge', text: p.key_from_env ? (zh() ? '环境变量' : 'env') : (zh() ? '已配置' : 'ready') })
      : null;
    const head = el('div', { class: 'pane-head' }, [
      el('div', { class: 'provider-title' }, [el('b', { text: providerName }), statusChip]),
      el('span', { class: 'muted', text: p.roles.map((r) => t(`role.${r}`)).join(zh() ? '、' : ', ') }),
    ]);
    row.append(head);
    if (p.needs_key) {
      const key = el('input', { type: 'password', placeholder: p.key_set ? `${p.key_hint} ${p.key_from_env ? t('provider.key.env') : t('provider.key.set')}` : (p.env || t('provider.key')), autocomplete: 'off' });
      const saveBtn = el('button', {
        text: t('provider.save'),
        onclick: async () => {
          if (!key.value.trim()) return;
          try { await save({ providers: { [p.id]: { api_key: key.value.trim() } } }); key.value = ''; toast(t('saved')); } catch (err) { fail(err); }
        },
      });
      const clear = el('button', {
        class: 'ghost', text: t('provider.clear'),
        onclick: async () => { try { await save({ providers: { [p.id]: { clear_key: true } } }); toast(t('saved')); } catch (err) { fail(err); } },
      });
      row.append(labeledField(t('provider.key'), key, {
        idPrefix: `provider-${p.id}-key`,
        ariaLabel: t('provider.keyFor', { provider: providerName }),
        extra: [saveBtn, p.key_set ? clear : null],
      }));
    }
    const url = el('input', { type: 'text', value: p.base_url_overridden ? p.base_url : '', placeholder: p.default_base_url || 'https://…' });
    url.addEventListener('change', () => save({ providers: { [p.id]: { base_url: url.value.trim() } } }).catch(fail));
    row.append(labeledField(t('provider.url'), url, {
      idPrefix: `provider-${p.id}-url`,
      ariaLabel: t('provider.urlFor', { provider: providerName }),
    }));
    box.append(row);
  }
  box.append(el('p', { class: 'note providers-path', text: `${zh() ? '设置文件' : 'Settings file'}: ${state.config.config_path}` }));
}

function drawHouse() {
  const box = document.getElementById('house');
  box.replaceChildren();
  const house = state.config.house_style;
  if (!house) {
    box.append(el('p', { class: 'note', text: zh() ? '尚未锁定。在画图页的「画布」里勾选「锁定统一样式」，会记下当前图稿的样式。' : 'Nothing is locked. Tick "Lock house style" under Canvas on the Draw page to keep the style of the current figure.' }));
    return;
  }
  const theme = state.meta.themes.find((x) => x.id === house.theme);
  const family = String(house.fontFamily || '').split(',')[0].replace(/['"]/g, '').trim();
  const swatches = (house.palette || []).filter((c) => /^#[0-9a-f]{3,8}$/i.test(c)).map((c) => el('i', { style: `background:${c}`, title: c }));
  const px = (v) => v != null && `${v} px`;
  const rows = [
    [zh() ? '图稿风格' : 'Figure style', theme && (theme.label[getLang()] || theme.label.zh)],
    [zh() ? '配色' : 'Colours', swatches.length && el('span', { class: 'house-colors' }, swatches)],
    [zh() ? '西文字体' : 'Font', family],
    [zh() ? '字号' : 'Text size', px(house.fontSize)],
    [zh() ? '线宽' : 'Line width', px(house.strokeWidth)],
    [zh() ? '圆角' : 'Corner radius', px(house.cornerRadius)],
  ].filter(([, value]) => value);
  box.append(el('dl', { class: 'house' }, rows.flatMap(([name, value]) => [el('dt', { text: name }), el('dd', {}, [value])])));
  box.append(el('div', { class: 'row' }, [el('button', {
    class: 'ghost', text: zh() ? '解除锁定' : 'Unlock',
    onclick: async () => { await save({ house_style: null }); document.getElementById('lock-style').checked = false; },
  })]));
}

function draw() {
  drawRoles();
  drawProviders();
  drawHouse();
  document.getElementById('lock-style').checked = Boolean(state.config.house_style);
}

export function setupSettings() {
  draw();
  on(EVENTS.LANG, draw);
  on(EVENTS.TAB, (e) => { if (e.detail === 'settings') draw(); });
}
