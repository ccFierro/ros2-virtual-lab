import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Activity, AlertTriangle, ArrowRight, Ban, Check, CircleHelp, Copy, Download, ExternalLink,
  FileText, Gauge, LayoutDashboard, Map as MapIcon, Monitor, Network, Play, Power, Radio,
  RefreshCw, Settings2, Shield, SlidersHorizontal, Terminal, Users, Wifi, X } from 'lucide-react';
import './style.css';

type Participant = { id: string; name: string; ip: string | null; connected: boolean; connected_s: number | null;
  last_telemetry_s: number | null; watchdog: boolean; locked: boolean; color: number[]; shape: string;
  pose: { position: number[]; orientation: number[] } | null; velocity_rad_s: number[] | null };
type Data = { type: string; backend: string; websocket: string; coppelia: boolean; participants: Participant[];
  capacity: number; host: string; port: number; uptime_s: number; sim_time_s: number | null;
  real_time_factor: number | null; telemetry_hz: number | null; lidar_hz: number | null;
  movement_locked: boolean; accepting_connections: boolean };
type State = { phase: string; error: string | null; data: Data | null; simulator: string };
type Settings = { coppeliaPath: string; scenePath: string; announcedIp: string; host: string; port: number;
  coppeliaPort: number; maxParticipants: number; telemetryHz: number; lidarHz: number;
  commandTimeoutS: number; maxLinearMS: number; maxAngularRadS: number };
type Interface = { ip: string; name: string; status: string; type: string };
type LabApi = { snapshot: () => Promise<{ state: State; settings: Settings; interfaces: Interface[]; simulatorPath: string }>;
  start: () => Promise<State>; stop: () => Promise<State>; simulator: (mode: 'open' | 'attach') => Promise<State>; command: (action: string, id?: string, enabled?: boolean) => Promise<void>;
  saveSettings: (s: Settings) => Promise<Settings>; interfaces: () => Promise<Interface[]>;
  select: (kind: 'coppelia' | 'scene') => Promise<string | null>; copy: (text: string) => Promise<void>;
  logs: () => Promise<string[]>; exportLogs: () => Promise<void>;
  onState: (cb: (value: State) => void) => () => void; onLog: (cb: (value: { level: string; line: string }) => void) => () => void };
declare global { interface Window { lab: LabApi } }

const tabs = [
  { key: 'dashboard', label: 'Dashboard', icon: LayoutDashboard }, { key: 'participants', label: 'Participantes', icon: Users },
  { key: 'scenarios', label: 'Escenarios', icon: MapIcon }, { key: 'diagnostics', label: 'Diagnóstico', icon: Activity },
  { key: 'settings', label: 'Configuración', icon: Settings2 }
] as const;
type Tab = typeof tabs[number]['key'];
const emptyState: State = { phase: 'stopped', error: null, data: null, simulator: 'closed' };
const fmt = (n: number | null | undefined, digits = 1) => n == null || !Number.isFinite(n) ? '—' : n.toFixed(digits);
const color = (v?: number[]) => v?.length ? `rgb(${v.slice(0, 3).map(x => Math.round(x * 255)).join(',')})` : '#84ccff';
const phaseName: Record<string, string> = { stopped: 'Detenido', starting: 'Iniciando', connecting: 'Conectando simulador', running: 'En línea', stopping: 'Deteniendo', error: 'Error' };
const phaseText = (s: State) => phaseName[s.phase] || s.phase;

function App() {
  const [tab, setTab] = useState<Tab>('dashboard');
  const [state, setState] = useState<State>(emptyState);
  const [settings, setSettings] = useState<Settings | null>(null);
  const [interfaces, setInterfaces] = useState<Interface[]>([]);
  const [simulatorPath, setSimulatorPath] = useState('');
  const [logs, setLogs] = useState<string[]>([]);
  const [filter, setFilter] = useState('TODOS');
  const [selected, setSelected] = useState<string | null>(null);
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    window.lab.snapshot().then(v => { setState(v.state); setSettings(v.settings); setInterfaces(v.interfaces); setSimulatorPath(v.simulatorPath); });
    window.lab.logs().then(setLogs);
    const offState = window.lab.onState(setState);
    const offLog = window.lab.onLog(({ line }) => setLogs(current => [...current, line].slice(-500)));
    const refresh = setInterval(() => window.lab.interfaces().then(setInterfaces).catch(() => {}), 5000);
    return () => { offState(); offLog(); clearInterval(refresh); };
  }, []);
  const data = state.data;
  const people = data?.participants || [];
  const active = people.filter(p => p.connected);
  const ip = settings?.host === '127.0.0.1' ? '' : settings?.announcedIp && interfaces.some(i => i.ip === settings.announcedIp) ? settings.announcedIp : interfaces[0]?.ip || '';
  const selectedPerson = people.find(p => p.id === selected) || null;
  const announce = (message: string) => { setNotice(message); setTimeout(() => setNotice(''), 3500); };
  const run = async (fn: () => Promise<unknown>) => { setBusy(true); try { await fn(); } catch (error) { announce(String(error)); } finally { setBusy(false); } };
  const command = (action: string, robotId?: string, enabled?: boolean) => run(() => window.lab.command(action, robotId, enabled));
  const copy = (value: string) => run(async () => { await window.lab.copy(value); announce('Copiado al portapapeles'); });
  const connectionCommand = `ros2 launch virtual_robot_connection connection.launch.py server_host:=${ip} server_port:=${settings?.port || 8765} participant_name:=docente01`;
  const bringupCommand = `ros2 launch virtual_robot_bringup bringup.launch.py server_host:=${ip} server_port:=${settings?.port || 8765} participant_name:=docente01`;
  const metric = (label: string, value: string, detail: string, icon: React.ReactNode, accent = '') =>
    <div className={`metric ${accent}`}><div className="metric-head"><span>{label}</span>{icon}</div><div className="metric-value">{value}</div><div className="metric-detail">{detail}</div></div>;

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Radio size={23}/></div><div><strong>ROS2 Virtual Lab</strong><small>INSTRUCTOR CONSOLE</small></div></div>
      <div className="nav-label">LABORATORIO</div>
      <nav>{tabs.map(item => <button key={item.key} className={`nav-item ${tab === item.key ? 'active' : ''}`} onClick={() => setTab(item.key)}><item.icon size={19}/><span>{item.label}</span>{tab === item.key && <ArrowRight size={15}/>}</button>)}</nav>
      <div className="sidebar-bottom"><div className="sidebar-status"><span className={`pulse ${state.phase}`}/><div><strong>{phaseText(state)}</strong><small>{state.phase === 'running' ? `${active.length} participantes conectados` : 'Sistema de laboratorio'}</small></div></div><div className="version">V0.3 · Windows Desktop</div></div>
    </aside>
    <main className="main">
      <header className="topbar"><div className="breadcrumb">ROS2 VIRTUAL LAB <span>/</span> {tabs.find(t => t.key === tab)?.label.toUpperCase()}</div><div className="top-right"><span className="date">CONSOLA DEL INSTRUCTOR</span><span className={`top-pill ${state.phase}`}><span className="pulse"/>{phaseText(state)}</span></div></header>
      <div className="content">
        {tab === 'dashboard' && <>
          <div className="page-heading"><div><div className="eyebrow">CENTRO DE CONTROL</div><h1>Tu laboratorio, en vivo.</h1><p>Inicia la sesión, observa la simulación y comparte la conexión con tu curso.</p></div><div className="heading-actions"><button className="button secondary" onClick={() => run(() => window.lab.stop())} disabled={busy || state.phase === 'stopped' || state.phase === 'stopping'}><Power size={17}/> Detener</button><button className="button primary" onClick={() => run(() => window.lab.start())} disabled={busy || !['stopped', 'error'].includes(state.phase)}><Play size={17} fill="currentColor"/> Iniciar laboratorio</button></div></div>
          {state.error && <div className="alert"><AlertTriangle size={18}/>{state.error}<button onClick={() => setTab('diagnostics')}>Ver diagnóstico <ArrowRight size={14}/></button></div>}
          <div className="dashboard-grid">
            <div className="hero-card"><div className="hero-glow"/><div className="card-kicker"><span className="tiny-dot"/> ESTADO DE LA SESIÓN</div><h2>{state.phase === 'running' ? 'Laboratorio operativo' : state.phase === 'stopped' ? 'Listo para comenzar' : phaseText(state)}</h2><p>{state.phase === 'running' ? 'El servidor WebSocket y la simulación están disponibles para los participantes.' : 'Inicia el laboratorio para abrir el servidor y conectar CoppeliaSim.'}</p><div className="hero-footer"><div><small>SIMULADOR</small><strong>{state.simulator === 'closed' ? 'Sin conexión' : state.simulator === 'existing' ? 'Instancia existente' : 'Abierto por la consola'}</strong></div><div><small>WEBSOCKET</small><strong>{data ? `Puerto ${data.port}` : '—'}</strong></div><div><small>ESCENARIO</small><strong>{settings?.scenePath.split(/[\\/]/).pop() || '—'}</strong></div></div></div>
            <div className="connection-card"><div className="card-kicker">RED DEL LABORATORIO <Network size={16}/></div><div className="ip-label">Dirección para participantes</div><div className="ip-value">{ip || '—'}<span>:{settings?.port || 8765}</span></div><p>{ip ? interfaces.find(i => i.ip === ip)?.name : 'No hay una interfaz IPv4 disponible'}</p><div className="connection-actions"><button onClick={() => copy(ip)} disabled={!ip}><Copy size={15}/> Copiar IP</button><button onClick={() => copy(`${ip}:${settings?.port || 8765}`)} disabled={!ip}><Copy size={15}/> IP y puerto</button></div></div>
            {metric('Participantes', String(active.length), `de ${data?.capacity ?? settings?.maxParticipants ?? '—'} plazas`, <Users size={19}/>, 'cyan')}
            {metric('Tiempo de sesión', data ? `${fmt(data.uptime_s, 0)} s` : '—', 'Desde el inicio del servidor', <Activity size={19}/>)}
            {metric('Tiempo simulado', data?.sim_time_s != null ? `${fmt(data.sim_time_s)} s` : '—', 'CoppeliaSim', <Gauge size={19}/>)}
            {metric('Factor tiempo real', data?.real_time_factor != null ? `${fmt(data.real_time_factor, 2)}×` : '—', 'Medición del simulador', <RefreshCw size={19}/>)}
            {metric('Telemetría', data?.telemetry_hz != null ? `${fmt(data.telemetry_hz)} Hz` : '—', 'Frecuencia efectiva', <Radio size={19}/>)}
            {metric('LiDAR', data?.lidar_hz != null ? `${fmt(data.lidar_hz)} Hz` : '—', 'Frecuencia efectiva', <Wifi size={19}/>)}
            <div className="wide-card"><div><div className="card-kicker">CONTROL DE LA SESIÓN</div><h3>Acciones del instructor</h3><p>Los bloqueos mantienen activas las conexiones y los sensores.</p></div><div className="action-stack"><button className="button soft" disabled={!data || busy} onClick={() => command(data?.movement_locked ? 'unlock_all' : 'lock_all')}>{data?.movement_locked ? <Check size={16}/> : <Ban size={16}/>} {data?.movement_locked ? 'Habilitar movimiento' : 'Bloquear movimiento'}</button><button className="button soft" disabled={!data || busy} onClick={() => command('admission', undefined, !data?.accepting_connections)}><Shield size={16}/>{data?.accepting_connections ? 'Cerrar ingresos' : 'Permitir ingresos'}</button><button className="button soft" disabled={busy || state.simulator !== 'closed'} onClick={() => run(() => window.lab.simulator('open'))}><Monitor size={16}/> Abrir CoppeliaSim</button><button className="button soft" disabled={busy} onClick={() => run(() => window.lab.simulator('attach'))}><RefreshCw size={16}/> Conectar a existente</button></div></div>
            <div className="wide-card commands"><div><div className="card-kicker">COMANDOS ROS 2</div><h3>Comparte la conexión</h3><p>Estos comandos corresponden a los launch publicados de la V0.2.</p></div><div className="command-actions"><button onClick={() => copy(connectionCommand)} disabled={!ip}><Copy size={15}/> Conexión individual</button><button onClick={() => copy(bringupCommand)} disabled={!ip}><Copy size={15}/> Bringup completo</button></div></div>
          </div>
        </>}
        {tab === 'participants' && <><div className="page-heading"><div><div className="eyebrow">SEGUIMIENTO EN TIEMPO REAL</div><h1>Participantes</h1><p>Robots conectados y datos medidos en CoppeliaSim.</p></div><div className="count-badge">{active.length} / {data?.capacity ?? settings?.maxParticipants ?? 10} activos</div></div><div className="participants-layout"><div className="panel"><div className="panel-title"><h3>Vista superior del laboratorio</h3><span>ACTUALIZACIÓN · 5 HZ</span></div><MapView people={people} selected={selected} onSelect={setSelected} enabled={settings?.scenePath.split(/[\\/]/).pop() === 'virtual_lab.ttt'}/><div className="map-caption"><span><i className="legend robot"/> Robots</span><span><i className="legend obstacle"/> Obstáculos</span><span>Posición global de CoppeliaSim</span></div></div><div className="panel list-panel"><div className="panel-title"><h3>Robots</h3><span>{active.length} EN LÍNEA</span></div>{people.length === 0 ? <div className="empty"><Users size={30}/><strong>Sin participantes</strong><p>Los robots aparecerán aquí cuando se conecten.</p></div> : people.map(p => <button className={`person ${selected === p.id ? 'selected' : ''}`} key={p.id} onClick={() => setSelected(p.id)}><div className="person-avatar" style={{ background: color(p.color) }}>{p.name.slice(0, 1).toUpperCase()}</div><div><strong>{p.name}</strong><small>{p.id} · {p.ip || 'IP no disponible'}</small></div><span className={`person-dot ${p.connected ? 'online' : ''}`}/></button>)}</div></div>{selectedPerson && <div className="panel detail-panel"><div className="panel-title"><h3>{selectedPerson.name}</h3><span>{selectedPerson.id}</span></div><div className="detail-grid"><div>Forma<strong>{selectedPerson.shape}</strong></div><div>Conexión<strong>{selectedPerson.connected ? 'En línea' : 'En espera'}</strong></div><div>Tiempo conectado<strong>{selectedPerson.connected_s == null ? '—' : `${fmt(selectedPerson.connected_s, 0)} s`}</strong></div><div>Última telemetría<strong>{selectedPerson.last_telemetry_s == null ? '—' : `${fmt(selectedPerson.last_telemetry_s)} s`}</strong></div><div>Posición global<strong>{selectedPerson.pose ? `${fmt(selectedPerson.pose.position[0], 2)}, ${fmt(selectedPerson.pose.position[1], 2)} m` : '—'}</strong></div><div>Orientación Z<strong>{selectedPerson.pose ? `${fmt(selectedPerson.pose.orientation[2], 2)} rad` : '—'}</strong></div><div>Ruedas izq./der.<strong>{selectedPerson.velocity_rad_s?.map(x => fmt(x, 2)).join(' / ') || '—'} rad/s</strong></div><div>Watchdog<strong>{selectedPerson.watchdog ? 'Detenido' : 'Sin activación'}</strong></div></div><div className="detail-actions"><button className="button soft" onClick={() => command(selectedPerson.locked ? 'unlock' : 'lock', selectedPerson.id)}>{selectedPerson.locked ? <Check size={16}/> : <Ban size={16}/>} {selectedPerson.locked ? 'Habilitar' : 'Bloquear'} movimiento</button><button className="button danger" onClick={() => command('disconnect', selectedPerson.id)}><X size={16}/> Desconectar</button></div></div>}</>}
        {tab === 'scenarios' && <><div className="page-heading"><div><div className="eyebrow">MUNDO VIRTUAL</div><h1>Escenarios</h1><p>Selecciona la escena antes de iniciar el laboratorio.</p></div></div><div className="scenario-card"><div className="scenario-art"><div className="art-ring one"/><div className="art-ring two"/><MapIcon size={54}/></div><div className="scenario-info"><div className="card-kicker">ESCENARIO DISPONIBLE · V0.2</div><h2>Virtual Lab</h2><p>Área de 5,5 × 3,5 m con obstáculos estáticos, modelo de robot diferencial y controlador Lua.</p><div className="scenario-meta"><span><Users size={15}/> Hasta 10 robots</span><span><Radio size={15}/> LiDAR virtual</span><span><Shield size={15}/> Física CoppeliaSim</span></div><div className="path-box"><FileText size={16}/><span>{settings?.scenePath || '—'}</span></div><button className="button secondary" disabled={state.phase === 'running' || state.phase === 'starting'} onClick={() => run(async () => { const path = await window.lab.select('scene'); if (path && settings) { const next = { ...settings, scenePath: path }; await window.lab.saveSettings(next); setSettings(next); announce('Escenario seleccionado; se verificará al iniciar.'); } })}><ExternalLink size={16}/> Seleccionar escena .ttt</button></div></div><div className="info-note"><CircleHelp size={18}/> La escena debe contener <code>/lab_controller/script</code>. Una escena ya abierta por el usuario no se reemplaza automáticamente; si es incompatible, el inicio mostrará el error.</div></>}
        {tab === 'diagnostics' && <><div className="page-heading"><div><div className="eyebrow">OBSERVABILIDAD</div><h1>Diagnóstico</h1><p>Registros locales del servidor, simulador y operaciones administrativas.</p></div><div className="heading-actions"><button className="button secondary" onClick={() => setLogs([])}>Limpiar vista</button><button className="button secondary" onClick={() => copy(logs.join('\n'))}><Copy size={16}/> Copiar</button><button className="button primary" onClick={() => run(() => window.lab.exportLogs())}><Download size={16}/> Exportar</button></div></div><div className="diagnostic-grid"><div className="diagnostic-item"><span className="pulse running"/> Backend <strong>{phaseText(state)}</strong></div><div className="diagnostic-item"><Wifi size={18}/> WebSocket <strong>{data ? `:${data.port}` : '—'}</strong></div><div className="diagnostic-item"><Monitor size={18}/> CoppeliaSim <strong>{state.simulator === 'closed' ? '—' : state.simulator === 'existing' ? 'Existente' : 'Iniciado'}</strong></div><div className="diagnostic-item"><Network size={18}/> IPv4 <strong>{ip || '—'}</strong></div></div><div className="terminal"><div className="terminal-top"><div><Terminal size={17}/> Registro de eventos</div><div className="filter-row">{['TODOS', 'INFO', 'WARNING', 'ERROR'].map(value => <button className={filter === value ? 'selected' : ''} key={value} onClick={() => setFilter(value)}>{value}</button>)}</div></div><div className="terminal-lines">{logs.filter(line => filter === 'TODOS' || line.includes(filter)).length ? logs.filter(line => filter === 'TODOS' || line.includes(filter)).map((line, index) => <div key={index} className={line.includes('ERROR') ? 'error-line' : line.includes('WARNING') ? 'warn-line' : ''}>{line}</div>) : <div className="terminal-empty">Sin registros para este filtro.</div>}</div></div><div className="info-note"><Shield size={18}/> El canal administrativo escucha solo en 127.0.0.1:8766 y requiere un token nuevo en cada inicio. Los registros rotan en la carpeta de usuario.</div></>}
        {tab === 'settings' && settings && <SettingsPage settings={settings} onSave={async next => { await window.lab.saveSettings(next); setSettings(next); announce('Configuración guardada. Reinicia el laboratorio para aplicarla.'); }} onSelect={async kind => { const path = await window.lab.select(kind); if (path) setSettings(current => current ? { ...current, [kind === 'scene' ? 'scenePath' : 'coppeliaPath']: path } : current); }} interfaces={interfaces} simulatorPath={simulatorPath} running={state.phase === 'running'}/>}
      </div>
    </main>{notice && <div className="toast"><AlertTriangle size={16}/>{notice}</div>}
  </div>;
}

function MapView({ people, selected, onSelect, enabled }: { people: Participant[]; selected: string | null; onSelect: (id: string) => void; enabled: boolean }) {
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [drag, setDrag] = useState<{ x: number; y: number } | null>(null);
  const obstacles = [-1.5, 0, 1.5];
  return <div className="map-wrap" onWheel={event => { event.preventDefault(); setZoom(z => Math.min(2.5, Math.max(0.7, z + (event.deltaY < 0 ? 0.1 : -0.1)))); }} onPointerDown={event => { if (event.target === event.currentTarget) { setDrag({ x: event.clientX - pan.x, y: event.clientY - pan.y }); event.currentTarget.setPointerCapture(event.pointerId); } }} onPointerMove={event => { if (drag) setPan({ x: event.clientX - drag.x, y: event.clientY - drag.y }); }} onPointerUp={() => setDrag(null)}>
    {enabled ? <svg viewBox="-3.2 -2.1 6.4 4.2" role="img" aria-label="Plano del laboratorio"><defs><pattern id="grid" width="0.25" height="0.25" patternUnits="userSpaceOnUse"><path d="M .25 0 L 0 0 0 .25" fill="none" stroke="#294154" strokeWidth=".006"/></pattern></defs><g transform={`translate(${pan.x / 70} ${pan.y / 70}) scale(${zoom})`}><rect x="-2.75" y="-1.75" width="5.5" height="3.5" fill="#111f2c" stroke="#456477" strokeWidth=".025" rx=".08"/><rect x="-2.75" y="-1.75" width="5.5" height="3.5" fill="url(#grid)"/>{obstacles.map(x => <rect key={x} x={x - .125} y="-.125" width=".25" height=".25" rx=".025" fill="#b76d42"/>)}{people.filter(p => p.connected && p.pose).map(p => { const [x, y] = p.pose!.position; const angle = -p.pose!.orientation[2] * 180 / Math.PI; return <g key={p.id} transform={`translate(${x} ${-y}) rotate(${angle})`} onClick={() => onSelect(p.id)} style={{ cursor: 'pointer' }}><circle r=".21" fill="none" stroke={selected === p.id ? '#fff' : color(p.color)} strokeWidth=".025" opacity=".7"/>{p.shape === 'rectangular' ? <rect x="-.11" y="-.085" width=".22" height=".17" rx=".02" fill={color(p.color)}/> : <circle r=".095" fill={color(p.color)}/>}<path d="M .12 0 L .23 -.055 L .23 .055 Z" fill="white"/><text y="-.28" textAnchor="middle" fontSize=".12" fill="white" transform={`rotate(${-angle})`}>{p.name}</text></g>; })}</g></svg> : <div className="map-unavailable">Mapa disponible para virtual_lab.ttt</div>}
    <div className="map-controls"><button onClick={() => setZoom(z => Math.min(2.5, z + .2))}>+</button><button onClick={() => { setZoom(1); setPan({ x: 0, y: 0 }); }}>⌖</button><button onClick={() => setZoom(z => Math.max(.7, z - .2))}>−</button></div>
  </div>;
}

function SettingsPage({ settings, onSave, onSelect, interfaces, simulatorPath, running }: { settings: Settings; onSave: (next: Settings) => Promise<void>; onSelect: (kind: 'coppelia' | 'scene') => Promise<void>; interfaces: Interface[]; simulatorPath: string; running: boolean }) {
  const [form, setForm] = useState(settings); const [error, setError] = useState(''); const [saved, setSaved] = useState(false);
  useEffect(() => setForm(settings), [settings]);
  const field = (label: string, key: keyof Settings, unit = '') => <label className="field"><span>{label}</span><div className="input-wrap"><input type={typeof form[key] === 'number' ? 'number' : 'text'} step="any" value={form[key]} onChange={event => setForm({ ...form, [key]: typeof form[key] === 'number' ? Number(event.target.value) : event.target.value })}/>{unit && <em>{unit}</em>}</div></label>;
  return <><div className="page-heading"><div><div className="eyebrow">PREFERENCIAS LOCALES</div><h1>Configuración</h1><p>Los cambios se guardan en AppData y se aplican en el siguiente inicio.</p></div><button className="button primary" onClick={() => onSave(form).then(() => { setSaved(true); setError(''); setTimeout(() => setSaved(false), 3000); }).catch(e => setError(String(e)))}><Check size={17}/>{saved ? 'Guardado' : 'Guardar cambios'}</button></div>{error && <div className="alert"><AlertTriangle size={18}/>{error}</div>}{running && <div className="info-note"><CircleHelp size={18}/> Reinicia el laboratorio para aplicar los cambios guardados.</div>}
    <div className="settings-grid"><section className="settings-card"><div className="section-heading"><Monitor size={19}/><div><h3>Simulación</h3><p>Ejecutable y escena de CoppeliaSim.</p></div></div><label className="field"><span>Ejecutable CoppeliaSim</span><div className="file-input"><input readOnly value={form.coppeliaPath || simulatorPath || 'Detección automática'}/><button onClick={async () => { await onSelect('coppelia'); }}>Examinar</button></div></label><label className="field"><span>Escenario predeterminado</span><div className="file-input"><input readOnly value={form.scenePath}/><button onClick={async () => { await onSelect('scene'); }}>Examinar</button></div></label>{field('Puerto ZeroMQ', 'coppeliaPort')}</section>
    <section className="settings-card"><div className="section-heading"><Network size={19}/><div><h3>Red</h3><p>Dirección y puerto visibles para las Raspberry.</p></div></div><label className="field"><span>Dirección de escucha</span><select value={form.host} onChange={event => setForm({ ...form, host: event.target.value })}><option value="0.0.0.0">Todas las interfaces (0.0.0.0)</option><option value="127.0.0.1">Solo este equipo (127.0.0.1)</option></select></label><label className="field"><span>IPv4 anunciada</span><select value={form.announcedIp} onChange={event => setForm({ ...form, announcedIp: event.target.value })}><option value="">Automática</option>{interfaces.map(i => <option key={i.ip} value={i.ip}>{i.ip} · {i.name} ({i.type})</option>)}</select></label>{field('Puerto WebSocket', 'port')}<p className="hint">Si los participantes no conectan, comprueba que el firewall de Windows permita el puerto seleccionado.</p></section>
    <section className="settings-card"><div className="section-heading"><SlidersHorizontal size={19}/><div><h3>Capacidad y frecuencia</h3><p>Recursos de la sesión.</p></div></div>{field('Participantes máximos', 'maxParticipants')}{field('Frecuencia de telemetría', 'telemetryHz', 'Hz')}{field('Frecuencia LiDAR', 'lidarHz', 'Hz')}</section>
    <section className="settings-card"><div className="section-heading"><Shield size={19}/><div><h3>Seguridad de movimiento</h3><p>Límites aplicados por el backend.</p></div></div>{field('Timeout watchdog', 'commandTimeoutS', 's')}{field('Velocidad lineal máxima', 'maxLinearMS', 'm/s')}{field('Velocidad angular máxima', 'maxAngularRadS', 'rad/s')}</section></div></>;
}

createRoot(document.getElementById('root')!).render(<App/>);
