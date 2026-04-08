const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert');

const html = fs.readFileSync('world_kernel/demo_index.html', 'utf8');
const scriptMatch = html.match(/<script>([\s\S]*)<\/script>/);
if (!scriptMatch) {
  throw new Error('Could not locate demo script');
}

function makeElement() {
  return {
    innerHTML: '',
    textContent: '',
    value: '',
    style: {},
    className: '',
    disabled: false,
    scrollTop: 0,
    scrollHeight: 0,
    appendChild() {},
    querySelectorAll() { return []; },
    querySelector() { return makeElement(); },
    addEventListener() {},
    classList: { add() {}, remove() {}, toggle() {} },
    nextElementSibling: { classList: { toggle() {} } },
  };
}

function makeSelect() {
  const el = makeElement();
  el.options = [];
  el.appendChild = function(option) { this.options.push(option); if (!this.value) this.value = option.value; };
  return el;
}

const elements = {
  grid: makeElement(),
  statusBar: makeElement(),
  nearbyBar: makeElement(),
  npcInfo: makeElement(),
  invStrip: makeElement(),
  dialogueBox: makeElement(),
  eventsPanel: makeElement(),
  memoryPanel: makeElement(),
  debugBox: makeElement(),
  actionType: makeSelect(),
  itemSelect: makeSelect(),
  utterance: makeElement(),
  sendBtn: makeElement(),
  mainContent: makeElement(),
};
elements.actionType.value = 'dialogue';

const context = {
  console,
  setInterval() {},
  fetch: async () => ({
    json: async () => ({
      state: {
        clock: 'Day 1 07:00',
        phase: 'dawn',
        player: { position: { x: 7, y: 5 }, scene_title: 'Village Plaza', scene_id: 'scene.plaza' },
        map: { width: 2, height: 2, tiles: [['plaza', 'path'], ['grass', 'grass']] },
        npcs: [
          {
            npc_id: 'npc.blacksmith.mira',
            name: 'Mira',
            role: 'blacksmith',
            near_player: true,
            position: { x: 7, y: 5 },
            held_items: [{ display_name: 'Loaner Hammer' }],
            wanted_item_tags: ['repair'],
            item_focus: 'Holding Loaner Hammer.',
            condition: { summary: 'Eyes irritated by forge smoke.', resolved: false, needs_item_tags: ['remedy'] },
            status: { code: 'shaken', summary: 'Mira is visibly shaken.', is_default: false },
            traits: ['focused', 'practical'],
            facts: [],
          }
        ],
        world_items: [],
        player_inventory: [
          { item_id: 'item.bread.ration', display_name: 'Bread Ration', description: 'bread', inspect_text: 'inspect', tags: ['food'] },
          { item_id: 'item.salve.small', display_name: 'Smoke Salve', description: 'salve', inspect_text: 'inspect', tags: ['remedy'] }
        ],
        nearby_item_ids: [],
        nearby_npc_ids: ['npc.blacksmith.mira'],
        recent_events: [
          { timestamp: '2026-04-01T07:00:00Z', summary: 'Morning bell.' }
        ]
      },
      kernel_world_state: null,
      dialogue: [],
      last_kernel_response: null,
      kernel_events: [],
    }),
  }),
  document: {
    getElementById(id) { return elements[id] || makeElement(); },
    createElement() { return makeElement(); },
    addEventListener() {},
  },
};

vm.createContext(context);
vm.runInContext(scriptMatch[1], context);

// After bootstrap runs via IIFE, manually set state and call render
vm.runInContext(`
S = {
  state: {
    clock: 'Day 1 07:00',
    phase: 'dawn',
    player: { position: { x: 7, y: 5 }, scene_title: 'Village Plaza', scene_id: 'scene.plaza' },
    map: { width: 2, height: 2, tiles: [['plaza', 'path'], ['grass', 'grass']] },
    npcs: [
      {
        npc_id: 'npc.blacksmith.mira',
        name: 'Mira',
        role: 'blacksmith',
        near_player: true,
        position: { x: 7, y: 5 },
        held_items: [{ display_name: 'Loaner Hammer' }],
        wanted_item_tags: ['repair'],
        item_focus: 'Holding Loaner Hammer.',
        condition: { summary: 'Eyes irritated by forge smoke.', resolved: false },
        status: { code: 'shaken', summary: 'Mira is visibly shaken.', is_default: false },
        traits: ['focused', 'practical'],
        facts: [],
      }
    ],
    world_items: [],
    player_inventory: [
      { item_id: 'item.bread.ration', display_name: 'Bread Ration', description: 'bread', inspect_text: 'inspect', tags: ['food'] },
      { item_id: 'item.salve.small', display_name: 'Smoke Salve', description: 'salve', inspect_text: 'inspect', tags: ['remedy'] }
    ],
    nearby_item_ids: [],
    nearby_npc_ids: ['npc.blacksmith.mira'],
    recent_events: [{ timestamp: '2026-04-01T07:00:00Z', summary: 'Morning bell.' }]
  },
  kernel_world_state: null,
  dialogue: [],
  last_kernel_response: null,
};
focusNpcId = null;
focusItemId = null;
`, context);

context.render();

// 1. Nearby bar should auto-select Mira and show her shaken status
assert.match(elements.nearbyBar.innerHTML, /Mira/, 'nearby bar should show Mira');
assert.match(elements.nearbyBar.innerHTML, /shaken/, 'nearby bar should show shaken status');
// focusNpcId is a let binding, check via eval in context
const autoFocused = vm.runInContext('focusNpcId', context);
assert.equal(autoFocused, 'npc.blacksmith.mira', 'should auto-focus nearby NPC');

// 2. NPC info panel should display condition and status
assert.match(elements.npcInfo.innerHTML, /Mira/, 'npc info should show name');
assert.match(elements.npcInfo.innerHTML, /shaken/, 'npc info should show shaken status');
assert.match(elements.npcInfo.innerHTML, /forge smoke/, 'npc info should show condition');

// 3. Inventory should render both items
assert.match(elements.invStrip.innerHTML, /Bread Ration/, 'inventory should show bread');
assert.match(elements.invStrip.innerHTML, /Smoke Salve/, 'inventory should show salve');

// 4. Status bar should show phase and location
assert.match(elements.statusBar.innerHTML, /dawn/, 'status should show phase');
assert.match(elements.statusBar.innerHTML, /Village Plaza/, 'status should show scene');

// 5. Events should render
assert.match(elements.eventsPanel.innerHTML, /Morning bell/, 'events should show bell');

// 6. Click inventory item to select it
vm.runInContext(`focusItemId = 'item.salve.small';`, context);
context.render();
assert.match(elements.invStrip.innerHTML, /active/, 'selected item should be active');

console.log('ok');
