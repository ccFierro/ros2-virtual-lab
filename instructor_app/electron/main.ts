import { app, BrowserWindow, dialog, ipcMain, clipboard } from 'electron';
import { spawn, ChildProcessWithoutNullStreams } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, readdirSync, statSync, writeFileSync, appendFileSync } from 'node:fs';
import { createConnection } from 'node:net';
import { networkInterfaces } from 'node:os';
import { join, resolve, basename, dirname } from 'node:path';
import { randomBytes } from 'node:crypto';
import WebSocket from 'ws';

type Settings = { coppeliaPath: string; scenePath: string; announcedIp: string; host: string; port: number;
  coppeliaPort: number; maxParticipants: number; telemetryHz: number; lidarHz: number;
  commandTimeoutS: number; maxLinearMS: number; maxAngularRadS: number };
type State = { phase: string; error: string | null; data: Record<string, unknown> | null; simulator: string };

const root = app.isPackaged ? process.resourcesPath : resolve(__dirname, '../..');
const sceneDefault = join(root, 'simulation', 'scenes', 'virtual_lab.ttt');
const settingsDefault: Settings = { coppeliaPath: '', scenePath: sceneDefault, announcedIp: '', host: '0.0.0.0',
  port: 8765, coppeliaPort: 23000, maxParticipants: 10, telemetryHz: 20, lidarHz: 5,
  commandTimeoutS: 0.5, maxLinearMS: 0.30, maxAngularRadS: 2.0 };
let win: BrowserWindow | null = null;
let backend: ChildProcessWithoutNullStreams | null = null;
let simulator: ChildProcessWithoutNullStreams | null = null;
let admin: WebSocket | null = null;
let token = '';
let state: State = { phase: 'stopped', error: null, data: null, simulator: 'closed' };
let settings: Settings;
let shuttingDown = false;

function userFile(name: string): string { mkdirSync(app.getPath('userData'), { recursive: true }); return join(app.getPath('userData'), name); }
function log(message: string, level = 'INFO'): void {
  const line = `${new Date().toISOString()} ${level} ${message.trim()}\n`;
  const path = userFile('instructor.log');
  try { if (existsSync(path) && statSync(path).size > 2_000_000) {
    writeFileSync(userFile('instructor.previous.log'), readFileSync(path)); writeFileSync(path, '');
  } } catch { /* log rotation is best effort */ }
  appendFileSync(path, line);
  win?.webContents.send('lab:log', { level, line: line.trim() });
}
function emit(): void { win?.webContents.send('lab:state', state); }
function phase(value: string, error: string | null = null): void { state = { ...state, phase: value, error }; emit(); }
function loadSettings(): Settings {
  try { const value = { ...settingsDefault, ...JSON.parse(readFileSync(userFile('settings.json'), 'utf8')) };
    if (!existsSync(value.scenePath) && basename(value.scenePath).toLowerCase() === 'virtual_lab.ttt') value.scenePath = sceneDefault;
    return value; }
  catch { return { ...settingsDefault }; }
}
function validate(value: Settings): void {
  const port = (n: number) => Number.isInteger(n) && n >= 1024 && n <= 65535;
  if (!['0.0.0.0', '127.0.0.1'].includes(value.host) || !port(value.port) || !port(value.coppeliaPort) ||
      !Number.isInteger(value.maxParticipants) || value.maxParticipants < 1 || value.maxParticipants > 10 ||
      !Number.isFinite(value.telemetryHz) || value.telemetryHz < 1 || value.telemetryHz > 20 ||
      !Number.isFinite(value.lidarHz) || value.lidarHz < 1 || value.lidarHz > 20 ||
      !Number.isFinite(value.commandTimeoutS) || value.commandTimeoutS < 0.1 || value.commandTimeoutS > 5 ||
      !Number.isFinite(value.maxLinearMS) || value.maxLinearMS <= 0 || value.maxLinearMS > 2 ||
      !Number.isFinite(value.maxAngularRadS) || value.maxAngularRadS <= 0 || value.maxAngularRadS > 10) {
    throw new Error('Parámetros de servidor fuera de rango');
  }
  if (!existsSync(value.scenePath) || !value.scenePath.toLowerCase().endsWith('.ttt')) throw new Error('Seleccione una escena .ttt existente');
  if (value.coppeliaPath && !existsSync(value.coppeliaPath)) throw new Error('No se encuentra CoppeliaSim');
  if (value.announcedIp && !/^\d{1,3}(\.\d{1,3}){3}$/.test(value.announcedIp)) throw new Error('IPv4 anunciada inválida');
}
function interfaces(): { ip: string; name: string; status: string; type: string }[] {
  return Object.entries(networkInterfaces()).flatMap(([name, addresses]) => (addresses || [])
    .filter(a => a.family === 'IPv4' && !a.internal).map(a => ({ ip: a.address, name, status: 'activo',
      type: /wi-?fi|wireless|wlan/i.test(name) ? 'Wi-Fi' : /ethernet|eth/i.test(name) ? 'Ethernet' : 'Otro' })));
}
function detectCoppelia(): string {
  if (settings.coppeliaPath && existsSync(settings.coppeliaPath)) return settings.coppeliaPath;
  const roots = [process.env.ProgramFiles, process.env['ProgramFiles(x86)']].filter((v): v is string => !!v);
  for (const folder of roots) {
    try {
      for (const entry of readdirSync(folder)) {
        if (!/coppeliasim/i.test(entry)) continue;
        for (const candidate of [join(folder, entry), ...readdirSync(join(folder, entry), { withFileTypes: true }).filter(v => v.isDirectory()).map(v => join(folder, entry, v.name))]) {
          for (const exe of ['coppeliaSim.exe', 'CoppeliaSim.exe']) {
            const path = join(candidate, exe);
            if (existsSync(path)) return path;
          }
        }
      }
    } catch { /* inaccessible installation folder */ }
  }
  return '';
}
function portOpen(port: number): Promise<boolean> {
  return new Promise(resolvePromise => {
    const socket = createConnection({ host: '127.0.0.1', port });
    socket.setTimeout(700);
    socket.once('connect', () => { socket.destroy(); resolvePromise(true); });
    socket.once('error', () => { socket.destroy(); resolvePromise(false); });
    socket.once('timeout', () => { socket.destroy(); resolvePromise(false); });
  });
}
async function awaitPort(port: number, timeoutMs: number): Promise<void> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (await portOpen(port)) return;
    await new Promise(done => setTimeout(done, 450));
  }
  throw new Error(`Puerto ${port} no disponible. Verifique CoppeliaSim y ZeroMQ.`);
}
function configFile(): string {
  const path = userFile('server.yaml');
  const base = readFileSync(join(root, 'config', 'server.yaml'), 'utf8');
  const updates: Record<string, string | number> = { host: settings.host, port: settings.port,
    coppelia_port: settings.coppeliaPort, max_participants: settings.maxParticipants,
    telemetry_hz: settings.telemetryHz, lidar_hz: settings.lidarHz,
    command_timeout_s: settings.commandTimeoutS };
  let output = base;
  for (const [key, value] of Object.entries(updates)) output = output.replace(new RegExp(`^${key}:.*$`, 'm'), `${key}: ${value}`);
  writeFileSync(path, output);
  return path;
}
function robotConfigFile(): string {
  const path = userFile('robot.yaml');
  let output = readFileSync(join(root, 'config', 'robot.yaml'), 'utf8');
  output = output.replace(/^max_linear_m_s:.*$/m, `max_linear_m_s: ${settings.maxLinearMS}`)
    .replace(/^max_angular_rad_s:.*$/m, `max_angular_rad_s: ${settings.maxAngularRadS}`);
  writeFileSync(path, output);
  return path;
}
async function connectAdmin(): Promise<void> {
  const socket = new WebSocket('ws://127.0.0.1:8766');
  admin = socket;
  await new Promise<void>((done, reject) => {
    const timer = setTimeout(() => reject(new Error('Canal administrativo no respondió')), 3000);
    socket.once('open', () => { clearTimeout(timer); socket.send(JSON.stringify({ token })); done(); });
    socket.once('error', error => { clearTimeout(timer); reject(error); });
  });
  socket.on('message', raw => {
    try { const msg = JSON.parse(raw.toString()); if (msg.type === 'status') { state.data = msg; phase('running'); }
      else if (msg.type === 'error') log(msg.message, 'ERROR'); } catch (error) { log(String(error), 'ERROR'); }
  });
  socket.on('close', () => { if (admin === socket) { admin = null; if (!shuttingDown && backend) phase('error', 'Canal administrativo desconectado'); } });
}
async function launchSimulator(): Promise<void> {
  phase('connecting');
  if (await portOpen(settings.coppeliaPort)) { state.simulator = simulator ? 'owned' : 'existing'; emit(); log('Conectando a CoppeliaSim existente; se conservará su escena.'); return; }
  const executable = detectCoppelia();
  if (!executable) throw new Error('CoppeliaSim no detectado. Seleccione su ejecutable en Configuración.');
  simulator = spawn(executable, ['-f', settings.scenePath], { cwd: dirname(executable), windowsHide: false });
  simulator.once('error', error => log(`CoppeliaSim: ${error}`, 'ERROR'));
  simulator.once('exit', code => { simulator = null; state.simulator = 'closed'; emit(); log(`CoppeliaSim terminó (${code})`, 'WARNING'); });
  state.simulator = 'owned'; emit();
  log(`Iniciando CoppeliaSim: ${basename(executable)}`);
  await awaitPort(settings.coppeliaPort, 30000);
}
async function start(): Promise<void> {
  if (backend || !['stopped', 'error'].includes(state.phase)) return;
  try {
    validate(settings);
    if (await portOpen(settings.port)) throw new Error(`El puerto ${settings.port} ya está ocupado. No se iniciará otro servidor.`);
    if (await portOpen(8766)) throw new Error('El puerto administrativo 8766 ya está ocupado.');
    phase('starting'); shuttingDown = false;
    await launchSimulator();
    token = randomBytes(32).toString('hex');
    const executable = app.isPackaged ? join(root, 'backend', 'ros2-lab-backend', 'ros2-lab-backend.exe') : join(root, '.venv', 'Scripts', 'python.exe');
    if (!existsSync(executable)) throw new Error(`Backend Python no encontrado: ${executable}`);
    const args = app.isPackaged ? [] : ['-m', 'server.main'];
    args.push('--config', configFile(), '--robot-config', robotConfigFile(), '--admin-token', token);
    backend = spawn(executable, args, { cwd: root, windowsHide: true, env: { ...process.env, VIRTUAL_LAB_RESOURCE_ROOT: root, PYTHONUNBUFFERED: '1' } });
    const launched = backend;
    backend.stdout.on('data', data => String(data).split(/\r?\n/).filter(Boolean).forEach(line => log(line)));
    backend.stderr.on('data', data => String(data).split(/\r?\n/).filter(Boolean).forEach(line => log(line,
      /ERROR|Traceback/.test(line) ? 'ERROR' : /WARNING/.test(line) ? 'WARNING' : 'INFO')));
    backend.once('error', error => { log(String(error), 'ERROR'); phase('error', String(error)); });
    backend.once('exit', code => { if (backend !== launched) return; backend = null; admin?.close(); admin = null; state.data = null;
      phase(shuttingDown ? 'stopped' : 'error', shuttingDown ? null : `Backend terminado (${code}). Revise Diagnóstico.`); });
    await awaitPort(8766, 30000);
    await connectAdmin();
  } catch (error) { if (backend) { backend.kill(); backend = null; } log(String(error), 'ERROR'); phase('error', String(error)); }
}
async function stop(): Promise<void> {
  if (!backend) { phase('stopped'); return; }
  phase('stopping'); shuttingDown = true;
  try { admin?.send(JSON.stringify({ action: 'stop' })); } catch { /* fallback below */ }
  const processRef = backend;
  await Promise.race([new Promise<void>(done => processRef.once('exit', () => done())), new Promise<void>(done => setTimeout(done, 15000))]);
  if (backend === processRef) processRef.kill();
  admin?.close(); admin = null;
  state.data = null; phase('stopped');
}
function command(action: string, robotId?: string, enabled?: boolean): void {
  if (!['lock_all', 'unlock_all', 'admission', 'lock', 'unlock', 'disconnect'].includes(action) ||
      (['lock', 'unlock', 'disconnect'].includes(action) && !/^robot_\d{2}$/.test(robotId || ''))) throw new Error('Comando inválido');
  if (!admin || admin.readyState !== WebSocket.OPEN) throw new Error('Laboratorio no disponible');
  admin.send(JSON.stringify({ action, robot_id: robotId, enabled }));
}
function ensureSender(event: Electron.IpcMainInvokeEvent): void {
  if (!win || event.sender !== win.webContents || event.senderFrame !== win.webContents.mainFrame) throw new Error('Origen IPC no autorizado');
}

if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on('second-instance', () => { win?.show(); win?.focus(); });
  app.whenReady().then(() => {
    settings = loadSettings();
    win = new BrowserWindow({ width: 1420, height: 900, minWidth: 960, minHeight: 650,
      backgroundColor: '#090f19', autoHideMenuBar: true,
      webPreferences: { preload: join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false, sandbox: true } });
    win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
    win.webContents.on('will-navigate', event => event.preventDefault());
    if (app.isPackaged) win.loadFile(join(root, 'app.asar', 'dist', 'index.html'));
    else win.loadURL('http://127.0.0.1:5173');
    win.on('closed', () => { win = null; });
    ipcMain.handle('lab:snapshot', event => { ensureSender(event); return { state, settings, interfaces: interfaces(), simulatorPath: detectCoppelia() }; });
    ipcMain.handle('lab:start', async event => { ensureSender(event); await start(); return state; });
    ipcMain.handle('lab:stop', async event => { ensureSender(event); await stop(); return state; });
    ipcMain.handle('lab:simulator', async (event, mode: string) => { ensureSender(event);
      if (!['open', 'attach'].includes(mode)) throw new Error('Operación inválida');
      if (mode === 'attach') { if (!await portOpen(settings.coppeliaPort)) throw new Error('No se detecta ZeroMQ de CoppeliaSim');
        state.simulator = simulator ? 'owned' : 'existing'; emit(); log('CoppeliaSim existente detectado'); }
      else { if (await portOpen(settings.coppeliaPort)) throw new Error('CoppeliaSim ya está disponible; use Conectar a existente');
        validate(settings); await launchSimulator(); phase(backend ? 'running' : 'stopped'); }
      return state; });
    ipcMain.handle('lab:command', (event, action: string, robotId?: string, enabled?: boolean) => { ensureSender(event); command(action, robotId, enabled); });
    ipcMain.handle('lab:settings', (event, value: Settings) => { ensureSender(event); validate(value); settings = value;
      writeFileSync(userFile('settings.json'), JSON.stringify(settings, null, 2)); log('Preferencias guardadas'); return settings; });
    ipcMain.handle('lab:interfaces', event => { ensureSender(event); return interfaces(); });
    ipcMain.handle('lab:select', async (event, kind: string) => { ensureSender(event); if (!['coppelia', 'scene'].includes(kind)) throw new Error('Selector inválido');
      const result = await dialog.showOpenDialog(win!, { properties: ['openFile'], filters: kind === 'scene' ?
        [{ name: 'Escenas CoppeliaSim', extensions: ['ttt'] }] : [{ name: 'Ejecutables', extensions: ['exe'] }] });
      return result.canceled ? null : result.filePaths[0]; });
    ipcMain.handle('lab:copy', (event, value: string) => { ensureSender(event); if (typeof value !== 'string' || value.length > 1024) throw new Error('Texto inválido'); clipboard.writeText(value); });
    ipcMain.handle('lab:logs', event => { ensureSender(event); try { return readFileSync(userFile('instructor.log'), 'utf8').split('\n').slice(-500); } catch { return []; } });
    ipcMain.handle('lab:export', async event => { ensureSender(event); const result = await dialog.showSaveDialog(win!, { defaultPath: 'ros2-virtual-lab-diagnostico.log' });
      if (!result.canceled && result.filePath) writeFileSync(result.filePath, existsSync(userFile('instructor.log')) ? readFileSync(userFile('instructor.log')) : ''); });
  });
  app.on('before-quit', event => { if (backend && !shuttingDown) { event.preventDefault(); stop().then(() => app.quit()); } });
}
