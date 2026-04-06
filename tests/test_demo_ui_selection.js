const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert');

const html = fs.readFileSync('world_kernel/demo_index.html', 'utf8');
const scriptMatch = html.match(/<script>([\s\S]*)<\/script>/);
if (!scriptMatch) {
  throw new Error('Could not locate demo script');
}

function makeSelect() {
  return {
    innerHTML: '',
    value: '',
    style: {},
    options: [],
    appendChild(option) {
      this.options.push(option);
      if (!this.value) {
        this.value = option.value;
      }
    },
    addEventListener() {},
  };
}

function makeElement() {
  const storedQueryNodes = new Map();
  return {
    innerHTML: '',
    textContent: '',
    value: '',
    style: {},
    className: '',
    disabled: false,
    appendChild() {},
    querySelectorAll() { return []; },
    querySelector(selector) {
      if (!storedQueryNodes.has(selector)) {
        storedQueryNodes.set(selector, { onclick: null, disabled: false });
      }
      return storedQueryNodes.get(selector);
    },
    addEventListener() {},
    classList: { add() {}, remove() {} },
  };
}

const elements = {
  grid: makeElement(),
  status: makeElement(),
  inventorySelection: makeElement(),
  inventory: makeElement(),
  inventoryDetail: makeElement(),
  itemSelect: makeSelect(),
  npcSelection: makeElement(),
  targetSelect: makeSelect(),
  actionType: { value: 'use', addEventListener() {} },
  utterance: makeElement(),
  selectionSummary: makeElement(),
  nearbyNpcItems: makeElement(),
  npcDetail: makeElement(),
  debug: makeElement(),
  events: makeElement(),
  interactButton: makeElement(),
  interactButtonLabel: makeElement(),
  dialogue: makeElement(),
};

const context = {
  console,
  setInterval() {},
  fetch: async () => ({
    json: async () => ({
      state: {
        clock: 'Day 1 07:00',
        phase: 'dawn',
        player: { position: { x: 6, y: 5 }, scene_title: 'Village Plaza', scene_id: 'scene.plaza' },
        map: { width: 1, height: 1, tiles: [['plaza']] },
        npcs: [],
        world_items: [],
        player_inventory: [],
        nearby_item_ids: [],
        nearby_npc_ids: [],
        recent_events: []
      },
      kernel_world_state: null,
      dialogue: [],
      last_kernel_response: null,
      kernel_events: [],
    }),
  }),
  document: {
    getElementById(id) {
      return elements[id];
    },
    createElement(tag) {
      if (tag === 'option') {
        return { value: '', textContent: '' };
      }
      return makeElement();
    },
  },
};

vm.createContext(context);
vm.runInContext(scriptMatch[1], context);

vm.runInContext(`
currentState = {
  state: {
    clock: 'Day 1 07:00',
    phase: 'dawn',
    player: { position: { x: 6, y: 5 }, scene_title: 'Village Plaza', scene_id: 'scene.plaza' },
    map: { width: 1, height: 1, tiles: [['plaza']] },
    npcs: [
      {
        npc_id: 'npc.blacksmith.mira',
        name: 'Mira',
        role: 'blacksmith',
        near_player: true,
        position: { x: 6, y: 5 },
        held_items: [],
        wanted_item_tags: ['repair'],
        item_focus: 'focus',
        condition: null,
        status: { code: 'shaken', summary: 'Mira is visibly shaken after the attack.', is_default: false },
      }
    ],
    world_items: [],
    player_inventory: [
      { item_id: 'item.bread.ration', display_name: 'Bread Ration', description: 'bread', inspect_text: 'inspect', tags: ['food'] },
      { item_id: 'item.salve.small', display_name: 'Smoke Salve', description: 'salve', inspect_text: 'inspect', tags: ['remedy'] }
    ],
    nearby_item_ids: [],
    nearby_npc_ids: ['npc.blacksmith.mira'],
    recent_events: []
  },
  kernel_world_state: null,
};
selectedInventoryItemId = 'item.bread.ration';
selectedTargetEntityId = 'player';
`, context);

context.render();
assert.equal(elements.targetSelect.value, 'player');
assert.match(elements.inventorySelection.innerHTML, /Selected item: Bread Ration/);
assert.match(elements.npcDetail.innerHTML, /Status: shaken/);

vm.runInContext(`selectedTargetEntityId = 'npc.blacksmith.mira';`, context);
context.render();
assert.equal(elements.targetSelect.value, 'npc.blacksmith.mira');
assert.match(elements.npcSelection.innerHTML, /Selected NPC: Mira/);
assert.match(elements.npcSelection.innerHTML, /Status: shaken/);

console.log('ok');
