'use strict';

(() => {
  const groups = {
    electrical: 'Electrical and network state', powertrain: 'Powertrain sensors', chassis: 'Chassis and tires',
    lighting: 'Exterior and interior lighting', body: 'Body and access', climate: 'Climate and seats'
  };
  const wording = {
    central_locked: 'Central locking', brake_pct: 'Brake pedal', hvac_power: 'Climate power',
    blower: 'Blower speed', ac_requested: 'A/C request', ac_compressor: 'A/C compressor',
    maf_g_s: 'Mass airflow', map_kpa: 'Manifold pressure', ambient_c: 'Outside temperature',
    intake_c: 'Intake temperature', transmission_c: 'Transmission temperature',
    steering_rate_deg_s: 'Steering rate', abs_active: 'ABS active', engine_runtime_s: 'Engine runtime',
    oxygen_b1s1_v: 'Oxygen sensor B1S1', oxygen_b1s2_v: 'Oxygen sensor B1S2',
    stft_b1_pct: 'Short-term fuel trim B1', ltft_b1_pct: 'Long-term fuel trim B1',
    catalyst_b1s1_c: 'Upstream catalyst temp', catalyst_b1s2_c: 'Downstream catalyst temp',
    vehicle_awake: 'Body network awake', powertrain_awake: 'Powertrain network awake'
  };
  const units = {
    deg_s: '°/s', m_s2: 'm/s²', g_s: 'g/s', kmh: 'km/h', kpa: 'kPa', lph: 'L/h',
    pct: '%', bar: 'bar', deg: '°', nm: 'Nm', km: 'km', c: '°C', s: 's', v: 'V'
  };
  const choices = {
    transmission_range: ['Park', 'Reverse', 'Neutral', 'Drive', 'Low'],
    vent: ['Face', 'Floor', 'Blend', 'Defrost'],
    wipers: ['Off', 'Intermittent', 'Low', 'High']
  };
  const vehicleButtons = [
    ['hood_open', 'Hood', 50, 17], ['driver_door', 'Driver', 21, 43],
    ['passenger_door', 'Passenger', 79, 43], ['rear_left_door', 'Rear left', 21, 60],
    ['rear_right_door', 'Rear right', 79, 60], ['trunk_open', 'Trunk', 50, 86],
    ['central_locked', 'Lock', 50, 55]
  ];
  const tires = [
    ['tire_fl_kpa', 'Front left tire', 14, 24], ['tire_fr_kpa', 'Front right tire', 86, 24],
    ['tire_rl_kpa', 'Rear left tire', 14, 76], ['tire_rr_kpa', 'Rear right tire', 86, 76]
  ];
  const inputRefs = new Map();
  const automation = new Map();
  const samples = [];
  const moduleRows = [];
  let latest;
  let schema;
  let offline = true;
  let loading = false;
  let mutating = false;
  let failedAt = 0;
  let lastSample = 0;
  let vehicleKey = '';
  let effective = {};
  let stickyUntil = 0;

  function title(key) {
    if (wording[key]) return wording[key];
    const plain = key.replace(new RegExp(`_(${Object.keys(units).join('|')})$`), '');
    return plain.replace(/(^.|_(fl|fr|rl|rr)\b|_)/g, (part, _, side) =>
      side ? ` ${{ fl: 'front left', fr: 'front right', rl: 'rear left', rr: 'rear right' }[side]}`
        : part === '_' ? ' ' : part.toUpperCase());
  }

  function status(text, error = false) {
    const label = byId('simulation-status');
    if (label.textContent !== text) label.textContent = text;
    label.dataset.error = error;
  }

  function change(field, value) {
    if (!offline) send('state.patch', { state: { [field]: value } }, field);
  }

  async function configure(patch) {
    if (mutating || offline) return;
    mutating = true;
    try {
      latest = await post('simulation', patch);
      stickyUntil = 0;
      render();
    } catch (error) {
      status(error.message, true);
      stickyUntil = performance.now() + 6000;
    } finally {
      mutating = false;
    }
  }

  function colorHex(value) {
    return '#' + ['red', 'green', 'blue'].map(key =>
      Math.round(value[`ambient_${key}`] ?? 0).toString(16).padStart(2, '0')).join('');
  }

  function checkInput(input, key) {
    if (input.type === 'checkbox') change(key, input.checked);
    else if (input.value !== '' && input.checkValidity()) change(key, Number(input.value));
    else input.reportValidity();
  }

  function addAutoButton(field, input, host) {
    const label = /^field-/.test(input.id) ? title(field) : control[field]?.[0] || switches[field] || 'Transmission';
    const button = node('button', 'Restore auto');
    button.type = 'button';
    button.className = 'restore-auto';
    button.setAttribute('aria-label', `Restore automatic ${label.toLowerCase()}`);
    button.addEventListener('click', event => {
      event.preventDefault();
      configure({ automatic: field });
    });
    button.hidden = true;
    host.append(button);
    automation.set(field, { input, button });
  }

  function addAdvancedInput(field, section) {
    const [key, , type, low, high, auto] = field;
    const row = node('div');
    row.className = 'vehicle-param';
    const label = node('label');
    const unit = Object.entries(units).find(([suffix]) => key.endsWith(`_${suffix}`))?.[1];
    label.textContent = unit ? `${title(key)} (${unit})` : title(key);
    const options = choices[key] ?? (key.startsWith('window_') && key.endsWith('_motion') ? ['Stopped', 'Opening', 'Closing'] : null);
    const input = node(options ? 'select' : 'input');
    input.id = `field-${key}`;
    label.htmlFor = input.id;
    if (options) optionList(input, options.map((value, index) => [index, value]));
    else {
      input.type = type === 'boolean' ? 'checkbox' : 'number';
      if (type !== 'boolean') {
        input.min = low;
        input.max = high;
        input.step = type === 'integer' ? '1' : 'any';
      }
    }
    input.disabled = true;
    input.addEventListener('change', () => checkInput(input, key));
    row.append(label, input);
    if (auto) addAutoButton(key, input, row);
    section.append(row);
    inputRefs.set(key, input);
  }

  function buildSchema(info) {
    const panes = {};
    for (const [group, label] of Object.entries(groups)) {
      const details = node('details');
      details.append(node('summary', label));
      const grid = node('div');
      grid.className = 'vehicle-param-grid';
      details.append(grid);
      byId('vehicle-parameters').append(details);
      panes[group] = grid;
      if (group === 'lighting') {
        const row = node('div');
        row.className = 'vehicle-param';
        const caption = node('label', 'Ambient color');
        const color = node('input');
        color.type = 'color';
        color.id = 'ambient-color';
        caption.htmlFor = color.id;
        color.addEventListener('change', () => {
          const rgb = color.value.slice(1).match(/../g).map(value => Number.parseInt(value, 16));
          send('state.patch', { state: { ambient_red: rgb[0], ambient_green: rgb[1], ambient_blue: rgb[2] } });
        });
        row.append(caption, color);
        grid.append(row);
      }
    }
    for (const field of info.fields) {
      const [key, group, , , , auto] = field;
      if (group !== 'base') {
        if (!['key_present', 'transmission_range', 'brake_pct'].includes(key)) addAdvancedInput(field, panes[group]);
      } else if (auto && byId(key)) {
        const container = byId(key).parentElement;
        container.classList.add('auto-host');
        addAutoButton(key, byId(key), container);
      }
    }
    byId('simulation-modules').replaceChildren();
    for (const ecu of info.modules) {
      const row = node('tr');
      const title = node('th', `${ecu.id} · ${ecu.name}`);
      title.scope = 'row';
      const live = node('td');
      const enable = node('input');
      enable.type = 'checkbox';
      enable.setAttribute('aria-label', `Enable ${ecu.id}`);
      const rate = node('select');
      rate.setAttribute('aria-label', `${ecu.id} broadcast period`);
      optionList(rate, Array.from({ length: 8 }, (_, i) => [i + 1, `${i + 1}×`]));
      const enabledCell = node('td');
      const rateCell = node('td');
      enabledCell.append(enable);
      rateCell.append(rate);
      const addresses = ecu.request === undefined ? '—' :
        `${ecu.request.toString(16).toUpperCase()} → ${ecu.response.toString(16).toUpperCase()}`;
      row.append(title, node('td', `CAN ${ecu.channel}`), live, enabledCell, rateCell,
        node('td', ecu.messages), node('td', addresses));
      byId('simulation-modules').append(row);
      enable.addEventListener('change', () => configure({ module: ecu.id, enabled: enable.checked }));
      rate.addEventListener('change', () => configure({ module: ecu.id, period_multiplier: Number(rate.value) }));
      moduleRows.push({ live, enable, rate });
    }
  }

  function setQuick(id, value) {
    const element = byId(id);
    if (document.activeElement !== element) element.value = value;
  }

  function render() {
    const ready = Boolean(latest && schema && !offline);
    byId('simulation-mode').disabled = byId('simulation-inputs').disabled = !ready;
    for (const input of inputRefs.values()) input.disabled = !ready;
    for (const row of moduleRows) row.enable.disabled = row.rate.disabled = !ready;
    const color = byId('ambient-color');
    if (color) color.disabled = !ready;
    for (const [key] of vehicleButtons) byId(`part-${key}`).disabled = !ready;
    if (!ready) {
      byId('cluster-mode').textContent = 'Mode unavailable';
      effective = {};
      drawVehicle();
      return;
    }
    const dynamic = latest.mode === 'dynamic';
    byId('cluster-mode').textContent = dynamic ? 'Dynamic mode' : 'Manual mode';
    setQuick('simulation-mode', latest.mode);
    setQuick('sleep-delay', latest.sleep_delay_s);
    const overridden = new Map(latest.overrides.map((index, i) => [index, latest.overridden_values[i]]));
    const stateValues = {};
    schema.fields.forEach(([key, , , , , auto], i) => {
      stateValues[key] = latest.values[i];
      const changed = overridden.has(i);
      const item = automation.get(key);
      if (item) {
        item.input.dataset.automatic = dynamic && auto && !changed;
        item.button.hidden = !dynamic || !changed;
      }
      const input = inputRefs.get(key);
      if (!input || fieldPending(key) || document.activeElement === input) return;
      const value = changed ? overridden.get(i) : stateValues[key];
      if (input.type === 'checkbox') input.checked = value;
      else if (input.tagName === 'SELECT') input.value = value;
      else input.value = Number(value.toFixed(5));
    });
    effective = stateValues;
    if (color && document.activeElement !== color) color.value = colorHex(effective);
    setQuick('drive-range', effective.transmission_range);
    setQuick('drive-pedal', fieldPending('accelerator_pct') ? byId('drive-pedal').value : effective.accelerator_pct);
    setQuick('drive-brake', fieldPending('brake_pct') ? byId('drive-brake').value : effective.brake_pct);
    byId('vehicle-key').checked = effective.key_present;
    byId('pedal-value').textContent = `${Number(byId('drive-pedal').value).toFixed(0)}%`;
    byId('brake-value').textContent = `${Number(byId('drive-brake').value).toFixed(0)}%`;
    byId('resume-automatic').disabled = !dynamic || !overridden.size;
    if (performance.now() >= stickyUntil) {
      const power = effective.cranking ? 'Cranking' : effective.engine_running ? 'Engine running' : 'Engine stopped';
      status(`${power} · Body ${effective.vehicle_awake ? 'awake' : 'asleep'} · Powertrain ${effective.powertrain_awake ? 'awake' : 'asleep'}`);
    }
    latest.modules.forEach(([enabled, online, rate, awake], i) => {
      const view = moduleRows[i];
      if (!view) return;
      view.live.textContent = !enabled ? 'Disabled' : !awake ? 'Asleep' : online ? 'Online' : 'Offline';
      view.live.dataset.online = online;
      if (document.activeElement !== view.enable) view.enable.checked = enabled;
      if (document.activeElement !== view.rate) view.rate.value = rate;
    });
    for (const [key, label] of vehicleButtons) {
      const button = byId(`part-${key}`);
      button.setAttribute('aria-pressed', String(Boolean(effective[key])));
      if (key === 'central_locked') button.textContent = effective[key] ? 'Locked' : 'Unlocked';
      button.title = `${label} ${effective[key] ? 'active' : 'inactive'}`;
    }
    for (const [key, label] of tires) {
      const output = byId(`view-${key}`);
      output.textContent = Math.round(effective[key]);
      output.setAttribute('aria-label', `${label} ${output.textContent} kPa`);
    }
    drawVehicle();
  }

  function drawVehicle() {
    const indicators = [
      'driver_door', 'passenger_door', 'rear_left_door', 'rear_right_door', 'hood_open', 'trunk_open',
      'low_beam', 'high_beam', 'parking_lights', 'daytime_running', 'fog_lights', 'rear_fog', 'brake_lights',
      'reverse_lights', 'left_turn', 'right_turn', 'dome_lights', 'footwell_lights', 'ambient_brightness_pct',
      'ambient_red', 'ambient_green', 'ambient_blue'
    ];
    const key = JSON.stringify(indicators.map(field => effective[field]));
    if (key === vehicleKey) return;
    vehicleKey = key;
    const ctx = byId('vehicle-drawing').getContext('2d');
    if (!ctx) return;
    ctx.clearRect(0, 0, 360, 420);
    const roundRect = (x, y, width, height, radius, fill, border) => {
      ctx.beginPath();
      ctx.roundRect(x, y, width, height, radius);
      ctx.fillStyle = fill;
      ctx.fill();
      if (border) {
        ctx.strokeStyle = border;
        ctx.lineWidth = 2;
        ctx.stroke();
      }
    };
    const axle = (y) => {
      for (const x of [93, 239]) roundRect(x, y, 28, 51, 7, '#101016', '#514b60');
    };
    axle(75);
    axle(294);
    roundRect(106, 30, 148, 358, 53, '#242131', '#847696');
    roundRect(119, 48, 122, 83, 29, effective.hood_open ? '#453156' : '#2a2639', '#554b64');
    roundRect(119, 315, 122, 55, 22, effective.trunk_open ? '#453156' : '#2a2639', '#554b64');
    roundRect(128, 137, 104, 167, 23, '#151422', '#6b577f');
    roundRect(137, 148, 86, 31, 10, '#383249');
    const intensity = Math.round((effective.ambient_brightness_pct ?? 0) * 2.55).toString(16).padStart(2, '0');
    const ambient = effective.ambient_brightness_pct > 0 ? colorHex(effective) + intensity : '#2b2639';
    roundRect(137, 186, 86, 102, 14, effective.dome_lights ? '#63425f' : '#282235', ambient);
    if (effective.footwell_lights) roundRect(140, 187, 80, 16, 5, '#a27499');
    for (const [field, x, y, sign] of [
      ['driver_door', 115, 151, -1], ['passenger_door', 245, 151, 1],
      ['rear_left_door', 115, 227, -1], ['rear_right_door', 245, 227, 1]
    ]) {
      ctx.save();
      ctx.translate(x, y);
      if (effective[field]) ctx.rotate(-sign * 0.39);
      roundRect(-10, 0, 20, 66, 6, effective[field] ? '#614a76' : '#343044', '#695a77');
      ctx.restore();
    }
    const lamp = (x, y, fill) => roundRect(x, y, 26, 8, 4, fill);
    const head = effective.high_beam ? '#a4c4ff' : effective.low_beam || effective.daytime_running ? '#e8ddff' :
      effective.parking_lights ? '#b5a4d6' : '#443b53';
    const tail = effective.brake_lights ? '#ff665c' : effective.parking_lights ? '#b65052' : '#533242';
    for (const x of [124, 210]) {
      lamp(x, 61, head);
      lamp(x, 78, effective.fog_lights ? '#ffdca4' : '#3a333f');
      lamp(x, 350, effective.reverse_lights ? '#eff0ff' : tail);
      lamp(x, 365, effective.rear_fog ? '#ff6b59' : '#46303e');
    }
    for (const [field, x] of [['left_turn', 101], ['right_turn', 233]]) {
      lamp(x, 101, effective[field] ? '#ffc576' : '#45394d');
      lamp(x, 331, effective[field] ? '#ffc576' : '#45394d');
    }
  }

  function drawHistory() {
    const ctx = byId('vehicle-history').getContext('2d');
    if (!ctx) return;
    ctx.clearRect(0, 0, 560, 112);
    const speedUnit = isUs() ? 'mph' : 'km/h';
    const speedLabel = node('span', `Speed (${speedUnit})`);
    const rpmLabel = node('span', 'Engine (rpm)');
    byId('history-key').replaceChildren(speedLabel, rpmLabel);
    ctx.strokeStyle = '#373044';
    for (let y = 16; y <= 96; y += 20) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(560, y);
      ctx.stroke();
    }
    for (const [index, max, color] of [[0, 255, '#bba1fa'], [1, 12000, '#ffae80']]) {
      ctx.strokeStyle = color;
      ctx.lineWidth = 2;
      ctx.beginPath();
      samples.forEach((sample, point) => {
        const x = 559 - (samples.length - 1 - point) * 559 / 119;
        const y = 103 - Math.min(max, sample[index]) * 91 / max;
        if (point) ctx.lineTo(x, y);
        else ctx.moveTo(x, y);
      });
      ctx.stroke();
    }
  }

  async function loadSchema() {
    if (schema || loading || offline || performance.now() < failedAt) return;
    loading = true;
    try {
      schema = await post('simulation/schema', {});
      buildSchema(schema);
      render();
    } catch (error) {
      status(error.message, true);
      failedAt = performance.now() + 3000;
    } finally {
      loading = false;
    }
  }

  for (const [key, label, x, y] of vehicleButtons) {
    const button = node('button', label);
    button.id = `part-${key}`;
    button.type = 'button';
    button.className = 'vehicle-point';
    button.disabled = true;
    button.style.left = `${x}%`;
    button.style.top = `${y}%`;
    button.addEventListener('click', () => change(key, !effective[key]));
    byId('vehicle-figure').append(button);
  }
  for (const [key, label, x, y] of tires) {
    const value = node('span', '—');
    value.id = `view-${key}`;
    value.className = 'tire-value';
    value.style.left = `${x}%`;
    value.style.top = `${y}%`;
    value.setAttribute('aria-label', label);
    byId('vehicle-figure').append(value);
  }

  optionList(byId('drive-range'), choices.transmission_range.map((value, i) => [i, value]));
  byId('drive-range').addEventListener('change', event => change('transmission_range', Number(event.target.value)));
  byId('vehicle-key').addEventListener('change', event => change('key_present', event.target.checked));
  byId('simulation-mode').addEventListener('change', event => configure({ mode: event.target.value }));
  byId('sleep-delay').addEventListener('change', event => {
    if (event.target.value !== '' && event.target.checkValidity()) configure({ sleep_delay_s: Number(event.target.value) });
  });
  byId('resume-automatic').addEventListener('click', () => configure({ automatic: 'all' }));
  for (const [id, output] of [['drive-pedal', 'pedal-value'], ['drive-brake', 'brake-value']]) {
    const slider = byId(id);
    slider.addEventListener('input', () => { byId(output).textContent = `${slider.value}%`; });
    slider.addEventListener('change', () => change(slider.dataset.field, Number(slider.value)));
  }
  window.addEventListener('vehiclelab:update', ({ detail }) => {
    offline = false;
    if (detail.simulation && !mutating) latest = detail.simulation;
    loadSchema();
    render();
    if (detail.type === 'update' && detail.state && performance.now() - lastSample >= 450) {
      lastSample = performance.now();
      samples.push([detail.state.speed_kmh, detail.state.rpm]);
      if (samples.length > 120) samples.shift();
      drawHistory();
    }
  });
  window.addEventListener('vehiclelab:disconnect', () => {
    offline = true;
    latest = undefined;
    status('Waiting for CANlab.');
    render();
  });
  window.addEventListener('vehiclelab:units', drawHistory);
  drawVehicle();
  drawHistory();
})();
