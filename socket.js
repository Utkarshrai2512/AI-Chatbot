import { io } from 'socket.io-client';
import { apiBase, getToken } from './api';

let socket;
export function getSocket() {
  if (!socket) socket = io(apiBase(), { autoConnect: false, auth: { token: getToken() } });
  socket.auth = { token: getToken() };
  if (!socket.connected) socket.connect();
  return socket;
}
export function disconnectSocket() {
  if (socket) { socket.disconnect(); socket = undefined; }
}
