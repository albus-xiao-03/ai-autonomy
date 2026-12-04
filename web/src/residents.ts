import {Matrix4, Vector3, type PerspectiveCamera} from 'three';
import type {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import './residents.css';

type Point = {x: number; z: number};
type Activity = {type: string; journey_id?: string; leg_id?: number; destination_id?: string; reason?: string; departing_at?: number; arriving_at?: number};
type Resident = {
  id: string; kind: 'resident'; name: string; driver: 'llm' | 'rule'; position: Point;
  node_id: string; health: number; needs: Record<string, number>; satisfaction: number;
  activity: Activity; removed?: boolean;
};
type Snapshot = {
  run_id: string; sequence: number; sim_time: number; lifecycle: string;
  entities: ({id: string; kind: string; removed?: boolean} | Resident)[];
};
type Marker = {resident: Resident; element: HTMLSpanElement; x: number; y: number};
const storageKey = 'city.resident.selection';
const driverLabel = (r: Resident) => r.driver === 'llm' ? 'LLM' : 'Rule';
const residentLabel = (r: Resident) => `${r.name} · ${driverLabel(r)} · ${r.id}`;

function element<K extends keyof HTMLElementTagNameMap>(tag: K, text = '') {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  return node;
}

export class ResidentTracker {
  private readonly overlay = element('div');
  private readonly inspector = element('section');
  private readonly detail = element('section');
  private readonly candidates = element('section');
  private readonly list = element('div');
  private readonly search = element('input');
  private readonly markers = new Map<string, Marker>();
  private readonly screen = new Vector3();
  private readonly transform = new Matrix4();
  private readonly projection = new Matrix4();
  private width = 0;
  private height = 0;
  private dirty = true;
  private snapshot?: Snapshot;
  private connected = false;
  private lastUpdate = '';
  private following = false;
  private selected: string | null = null;
  private candidateIds: string[] = [];

  constructor(
    private readonly viewport: HTMLElement, private readonly camera: PerspectiveCamera,
    private readonly orbit: OrbitControls, private readonly inspect: (id: string | null) => void,
  ) {
    this.overlay.className = 'resident-markers';
    this.overlay.setAttribute('aria-hidden', 'true');
    viewport.append(this.overlay);
    this.inspector.className = 'resident-inspector';
    this.detail.className = 'resident-detail';
    this.candidates.className = 'resident-candidates';
    this.list.className = 'resident-directory';
    const label = element('label', 'Find a resident');
    this.search.type = 'search';
    this.search.placeholder = 'Name, ID or driver';
    this.search.addEventListener('input', () => this.buildList());
    label.append(this.search);
    this.inspector.append(this.candidates, this.detail, label, this.list);
    this.inspector.addEventListener('click', event => {
      const button = (event.target as HTMLElement).closest('button');
      if (!button) return;
      if (button.dataset.residentId) this.select(button.dataset.residentId);
      if (button.dataset.action === 'locate') this.locate();
      if (button.dataset.action === 'follow') {
        this.following = !this.following;
        if (this.following) this.locate();
        this.persist();
        this.renderDetail();
      }
    });
  }

  get selectedId() { return this.selected; }
  get lastUpdatedAt() { return this.lastUpdate; }

  private persist() {
    try {
      sessionStorage.setItem(storageKey, JSON.stringify({
        run: this.snapshot?.run_id, id: this.selected, follow: this.following,
      }));
    } catch { /* Inspection also works with browser storage disabled. */ }
  }

  private select(id: string | null) {
    if (id !== this.selected) this.following = false;
    this.selected = id;
    this.dirty = true;
    this.persist();
    this.renderDetail();
    this.inspect(id);
  }

  clear() {
    this.selected = null;
    this.following = false;
    this.candidateIds = [];
    this.dirty = true;
    this.persist();
    this.renderCandidates();
    this.renderDetail();
  }

  update(snapshot: Snapshot) {
    const newRun = snapshot.run_id !== this.snapshot?.run_id;
    if (newRun) {
      this.selected = null;
      this.following = false;
      this.candidateIds = [];
      this.search.value = '';
      try {
        const saved = JSON.parse(sessionStorage.getItem(storageKey) || 'null');
        if (saved?.run === snapshot.run_id) {
          this.selected = saved.id;
          this.following = !!saved.follow;
        }
      } catch { /* Start with an empty selection. */ }
    }
    this.snapshot = snapshot;
    this.connected = true;
    this.lastUpdate = new Date().toISOString();
    const residents = snapshot.entities.filter((e): e is Resident => e.kind === 'resident' && !e.removed);
    const live = new Set(residents.map(r => r.id));
    let listChanged = newRun;
    for (const [id, marker] of this.markers) {
      if (!live.has(id)) {
        marker.element.remove();
        this.markers.delete(id);
        listChanged = true;
      }
    }
    for (const resident of residents) {
      const current = this.markers.get(resident.id);
      if (current) {
        listChanged ||= residentLabel(current.resident) !== residentLabel(resident);
        current.resident = resident;
      } else {
        const marker = element('span');
        marker.dataset.residentId = resident.id;
        marker.className = 'resident-marker';
        this.overlay.append(marker);
        this.markers.set(resident.id, {resident, element: marker, x: 0, y: 0});
        listChanged = true;
      }
    }
    if (!this.selected || !live.has(this.selected)) {
      this.selected = null;
      this.following = false;
    }
    if (newRun) this.persist();
    if (listChanged) {
      this.buildList();
      this.renderCandidates();
    }
    if (this.following) this.locate();
    this.dirty = true;
    this.renderDetail();
  }

  disconnected() {
    this.connected = false;
    this.renderDetail();
  }

  private locate() {
    const marker = this.selected && this.markers.get(this.selected);
    if (!marker) return;
    const {x, z} = marker.resident.position;
    this.camera.position.x += x - this.orbit.target.x;
    this.camera.position.y -= this.orbit.target.y;
    this.camera.position.z += z - this.orbit.target.z;
    this.orbit.target.set(x, 0, z);
    this.orbit.update();
  }

  frame() {
    const width = this.viewport.clientWidth, height = this.viewport.clientHeight;
    if (!this.dirty && this.width === width && this.height === height &&
        this.transform.equals(this.camera.matrixWorld) && this.projection.equals(this.camera.projectionMatrix)) return;
    this.width = width;
    this.height = height;
    this.transform.copy(this.camera.matrixWorld);
    this.projection.copy(this.camera.projectionMatrix);
    for (const [id, marker] of this.markers) {
      const {x, z} = marker.resident.position;
      this.screen.set(x, 0, z).project(this.camera);
      marker.x = (this.screen.x + 1) * width / 2;
      marker.y = (1 - this.screen.y) * height / 2;
      marker.element.hidden = this.screen.z < -1 || this.screen.z > 1 ||
        marker.x < 0 || marker.y < 0 || marker.x > width || marker.y > height;
      marker.element.dataset.driver = marker.resident.driver;
      marker.element.classList.toggle('selected', id === this.selected);
      marker.element.style.transform = `translate(${marker.x}px, ${marker.y}px)`;
    }
    this.dirty = false;
  }

  pick(clientX: number, clientY: number) {
    this.frame();
    const rect = this.viewport.getBoundingClientRect();
    const x = clientX - rect.left, y = clientY - rect.top;
    const ids = [...this.markers.entries()]
      .filter(([, m]) => !m.element.hidden && Math.hypot(m.x - x, m.y - y) <= 10)
      .map(([id]) => id).sort();
    if (!ids.length) return false;
    this.candidateIds = ids.length > 1 ? ids : [];
    this.renderCandidates();
    this.select(ids.length === 1 ? ids[0] : ids.find(id => id === this.selected) ?? null);
    return true;
  }

  attach(panel: HTMLElement) {
    if (this.inspector.parentNode !== panel) panel.append(this.inspector);
  }

  private button(resident: Resident) {
    const button = element('button', residentLabel(resident));
    button.dataset.residentId = resident.id;
    return button;
  }

  private buildList() {
    const query = this.search.value.trim().toLowerCase();
    const residents = [...this.markers.values()].map(m => m.resident)
      .filter(r => residentLabel(r).toLowerCase().includes(query)).sort((a, b) => a.id.localeCompare(b.id));
    this.list.replaceChildren(...residents.map(r => this.button(r)));
    if (!residents.length) this.list.append(element('p', 'No matching residents.'));
  }

  private renderCandidates() {
    this.candidates.replaceChildren();
    if (!this.candidateIds.length) return;
    this.candidates.append(element('h3', 'Residents at this point'));
    for (const id of this.candidateIds) {
      const marker = this.markers.get(id);
      if (marker) this.candidates.append(this.button(marker.resident));
    }
  }

  private renderDetail() {
    const r = this.selected && this.markers.get(this.selected)?.resident;
    const s = this.snapshot;
    if (!r || !s) {
      for (const key of Object.keys(this.detail.dataset)) delete this.detail.dataset[key];
      this.detail.replaceChildren();
      return;
    }
    this.detail.dataset.residentId = r.id;
    this.detail.dataset.sequence = String(s.sequence);
    this.detail.dataset.simTime = String(s.sim_time);
    this.detail.dataset.runId = s.run_id;
    const fields = element('dl');
    const add = (label: string, value: string) => fields.append(element('dt', label), element('dd', value));
    add('ID', r.id);
    add('Driver', driverLabel(r));
    add('Position', `${r.position.x.toFixed(2)} m east, ${r.position.z.toFixed(2)} m north`);
    add('Routing node', r.node_id);
    add('Activity', [r.activity.type, r.activity.reason].filter(Boolean).join(' · '));
    if (r.activity.destination_id) add('Destination', r.activity.destination_id);
    if (r.activity.type === 'travel') {
      add('Journey', String(r.activity.journey_id));
      add('Leg', `${r.activity.leg_id} · ${r.activity.departing_at}–${r.activity.arriving_at} s`);
    }
    add('Health', r.health.toFixed(1));
    for (const [need, value] of Object.entries(r.needs)) add(need, value.toFixed(1));
    add('Satisfaction', r.satisfaction.toFixed(1));
    const locate = element('button', 'Locate'), follow = element('button', this.following ? 'Stop following' : 'Follow');
    locate.dataset.action = 'locate';
    follow.dataset.action = 'follow';
    follow.setAttribute('aria-pressed', String(this.following));
    const status = this.connected ? s.lifecycle : `Disconnected · last update ${this.lastUpdate}`;
    this.detail.replaceChildren(element('h3', r.name), element('small', `${status} · ${s.sim_time} s · snapshot ${s.sequence}`),
      fields, locate, follow);
  }
}
