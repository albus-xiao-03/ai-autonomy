import {parseSeed, stringifySeedJSON} from './seed';

type Data = Record<string, any>;
type Role = 'resident' | 'mayor';
const roles: Role[] = ['resident', 'mayor'];
const element = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

export const setupDialog = `<dialog id="setup"><h2>Start a new city</h2>
<p id="revision-path"></p><details><summary>Reviewed input hashes</summary><pre id="revision-hashes"></pre></details>
<div class="form"><label>Random seed<input id="seed" type="text" inputmode="numeric" pattern="[0-9]+" maxlength="20"></label></div>
${roles.map(role => `<fieldset><legend>${role === 'mayor' ? 'Mayor' : 'Resident'}</legend>
<div id="${role}-tuple"></div><button id="${role}-refresh">List installed models</button>
<label>Model<select id="${role}-model"></select></label>
<details><summary>Role prompt</summary><small id="${role}-file"></small><pre id="${role}-prompt"></pre></details></fieldset>`).join('')}
<details><summary>Edit run TOML</summary><label>Run manifest<textarea id="advanced" spellcheck="false"></textarea></label></details>
<details><summary>Resolved settings</summary><pre id="resolved"></pre></details>
<p id="revision-status" role="status"></p><div id="setup-error" class="error" role="alert"></div>
<div class="actions"><button id="close-setup">Close</button><button id="save-revision">Save revision</button>
<button id="reload-revision">Reload revision</button><button id="start" class="primary">Start simulation</button></div></dialog>`;

export function setupEditor(request: (path: string, body?: unknown) => Promise<Data>,
                            showMap: (map: Data) => void, connected: (run: Data) => Promise<void>) {
  const dialog = element<HTMLDialogElement>('setup');
  const source = element<HTMLTextAreaElement>('advanced');
  const seed = element<HTMLInputElement>('seed');
  const status = element('revision-status');
  const error = element('setup-error');
  let loaded: Data;
  let storageKey = "";
  let pending: string | null = null;
  let choices: Partial<Record<Role, Data>> = {};
  let busy = false;
  const review = () => ({revision_id: loaded.revision_id, expected_hash: loaded.revision_sha256});
  const dirty = () => source.value !== loaded.toml.replace(/\r\n?/g, '\n') ||
    seed.value !== String(loaded.configuration.seed) || Object.keys(choices).length > 0;

  function refreshButtons() {
    const changed = dirty();
    element<HTMLButtonElement>('start').disabled = busy || !!pending || changed;
    element<HTMLButtonElement>('save-revision').disabled = busy || !!pending || !changed;
    element<HTMLButtonElement>('reload-revision').disabled = busy;
    if (!pending) status.textContent = changed ? 'Save your changes, then reload the saved revision to start.' : '';
  }
  async function operate(action: () => Promise<void>) {
    if (busy) return;
    busy = true;
    error.textContent = '';
    // Lock every editable control while a review, save or start request is pending.
    const controls = dialog.querySelectorAll<HTMLInputElement>('input, textarea, select, button');
    controls.forEach(control => { control.disabled = true; });
    try { await action(); }
    catch (e) { error.textContent = (e as Error).message; }
    finally {
      busy = false;
      controls.forEach(control => { control.disabled = false; });
      refreshButtons();
    }
  }
  function display(next: Data) {
    loaded = next;
    pending = null;
    choices = {};
    source.value = next.toml;
    seed.value = String(next.configuration.seed);
    element('revision-path').textContent = next.path;
    element('revision-hashes').textContent = [
      'TOML  '+next.toml_sha256, 'Resolved configuration  '+next.configuration_sha256,
      'Map  '+next.map_sha256, 'Reviewed revision  '+next.revision_sha256,
    ].join('\n');
    element('resolved').textContent = stringifySeedJSON(next.configuration, 2);
    for (const role of roles) {
      const model = next.configuration.inference[role];
      element(role+'-tuple').textContent = model.endpoint+' · '+model.model_digest;
      element<HTMLSelectElement>(role+'-model').replaceChildren(new Option(model.model, ''));
      element(role+'-file').textContent = next.roles[role].reference+' · '+next.roles[role].sha256;
      element(role+'-prompt').textContent = next.roles[role].prompt;
    }
    if (storageKey) {
      try { sessionStorage.setItem(storageKey, next.revision_id); } catch { /* Storage is optional. */ }
    }
    showMap(next.map);
    refreshButtons();
  }
  for (const role of roles) {
    const select = element<HTMLSelectElement>(role+'-model');
    select.onchange = () => {
      if (select.value) choices[role] = JSON.parse(select.value);
      else delete choices[role];
      refreshButtons();
    };
    element(role+'-refresh').onclick = () => operate(async () => {
      if (source.value !== loaded.toml.replace(/\r\n?/g, '\n') || pending) throw new Error('Reload the edited TOML before refreshing its model catalog.');
      const {models} = await request('/setup/models/'+role, review());
      const current = loaded.configuration.inference[role];
      select.replaceChildren(new Option(current.model+' (loaded)', ''),
        ...models.map((model: Data) => new Option(model.model+' · '+model.model_digest, JSON.stringify(model))));
      delete choices[role];
    });
  }
  seed.oninput = source.oninput = refreshButtons;
  element('save-revision').onclick = () => operate(async () => {
    const changedSeed = seed.value !== String(loaded.configuration.seed);
    const result = await request('/setup/revisions', {
      ...review(), toml: source.value === loaded.toml.replace(/\r\n?/g, '\n') ? loaded.toml : source.value,
      ...(changedSeed ? {seed: String(parseSeed(seed.value))} : {}), models: choices,
    });
    pending = result.revision_id;
    status.textContent = 'Saved '+result.path+'. Reload this revision to review and start.';
  });
  element('reload-revision').onclick = () => operate(async () => {
    display(await request('/setup?revision_id='+encodeURIComponent(pending ?? loaded.revision_id)));
  });
  element('start').onclick = () => operate(async () => {
    if (dirty() || pending) return;
    const result = await request('/runs', review());
    dialog.close();
    await connected(result);
  });
  element('close-setup').onclick = () => dialog.close();
  element('new-run').onclick = () => { showMap(loaded.map); dialog.showModal(); };
  return async () => {
    const initial = await request('/setup');
    storageKey = 'city.setup.' + initial.revision_id;
    let saved: string | null = null;
    try { saved = sessionStorage.getItem(storageKey); } catch { /* Storage is optional. */ }
    if (saved && saved !== initial.revision_id) {
      try { display(await request('/setup?revision_id='+encodeURIComponent(saved))); return; }
      catch (e) { error.textContent = 'Cannot reopen the saved revision. '+(e as Error).message; }
    }
    display(initial);
  };
}
