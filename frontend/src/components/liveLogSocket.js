import { io } from 'socket.io-client'

const WS_URL = import.meta.env.VITE_API_URL || ''

let socket = null
let socketToken = null

export function resetLiveLogSocket() {
  if (socket) {
    socket.disconnect()
    socket = null
  }
  socketToken = null
}

export function getLiveLogSocket() {
  const token = localStorage.getItem('cm_token') || ''
  if (!socket || socketToken !== token) {
    resetLiveLogSocket()
    socket = io(WS_URL, {
      transports: ['websocket'],
      query: { token },
    })
    socketToken = token
  }
  return socket
}
