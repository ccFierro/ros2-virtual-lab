import { contextBridge, ipcRenderer } from 'electron';

contextBridge.exposeInMainWorld('lab', {
  snapshot: () => ipcRenderer.invoke('lab:snapshot'),
  start: () => ipcRenderer.invoke('lab:start'),
  stop: () => ipcRenderer.invoke('lab:stop'),
  simulator: (mode: 'open' | 'attach') => ipcRenderer.invoke('lab:simulator', mode),
  command: (action: string, robotId?: string, enabled?: boolean) => ipcRenderer.invoke('lab:command', action, robotId, enabled),
  saveSettings: (settings: unknown) => ipcRenderer.invoke('lab:settings', settings),
  interfaces: () => ipcRenderer.invoke('lab:interfaces'),
  select: (kind: 'coppelia' | 'scene') => ipcRenderer.invoke('lab:select', kind),
  copy: (value: string) => ipcRenderer.invoke('lab:copy', value),
  logs: () => ipcRenderer.invoke('lab:logs'),
  exportLogs: () => ipcRenderer.invoke('lab:export'),
  onState: (callback: (value: unknown) => void) => { const listener = (_: unknown, value: unknown) => callback(value);
    ipcRenderer.on('lab:state', listener); return () => ipcRenderer.removeListener('lab:state', listener); },
  onLog: (callback: (value: unknown) => void) => { const listener = (_: unknown, value: unknown) => callback(value);
    ipcRenderer.on('lab:log', listener); return () => ipcRenderer.removeListener('lab:log', listener); }
});
