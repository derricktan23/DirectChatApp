import { useCallback, useEffect, useRef, useState } from 'react';
import { WsServerEvent } from '../types/message';

export type ConnectionStatus = 'connecting' | 'connected' | 'disconnected';

interface UseWebSocketResult {
  connectionStatus: ConnectionStatus;
  onlineUserIds: number[];
  sendJson: (payload: Record<string, unknown>) => boolean;
}

export function useWebSocket(
  userId: number | null,
  onEvent?: (event: WsServerEvent) => void,
): UseWebSocketResult {
  const [connectionStatus, setConnectionStatus] = useState<ConnectionStatus>('disconnected');
  const [onlineUserIds, setOnlineUserIds] = useState<number[]>([]);
  const wsRef = useRef<WebSocket | null>(null);
  const onEventRef = useRef(onEvent);

  // Keep latest callback ref so updating state handlers does not reconnect the WebSocket
  useEffect(() => {
    onEventRef.current = onEvent;
  }, [onEvent]);

  useEffect(() => {
    if (userId === null) {
      setConnectionStatus('disconnected');
      setOnlineUserIds([]);
      return;
    }

    let isCurrent = true;
    let socket: WebSocket | null = null;
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/api/v1/ws/${userId}`;

    console.debug('[WS] Connecting to', wsUrl);
    setConnectionStatus('connecting');

    // WHY: Defer WebSocket creation by one tick so React 18 StrictMode's synthetic
    // mount->unmount->remount in dev cancels the first timer instead of opening a
    // throwaway socket that would consume offline catch-up messages before closing.
    const connectTimer = window.setTimeout(() => {
      if (!isCurrent) return;

      socket = new WebSocket(wsUrl);
      wsRef.current = socket;

      socket.onopen = () => {
        if (!isCurrent) return;
        console.debug('[WS] Connected for user', userId);
        setConnectionStatus('connected');
      };

      socket.onmessage = (event: MessageEvent<string>) => {
        if (!isCurrent) return;
        try {
          const data = JSON.parse(event.data) as WsServerEvent;
          console.debug('[WS] Received event:', data);

          if (data.type === 'presence' && Array.isArray(data.online_users)) {
            setOnlineUserIds(data.online_users);
          }

          onEventRef.current?.(data);
        } catch (err) {
          console.debug('[WS] Failed to parse incoming message:', event.data, err);
        }
      };

      socket.onerror = (event) => {
        if (!isCurrent) return;
        console.debug('[WS] Socket error:', event);
      };

      socket.onclose = (event: CloseEvent) => {
        console.debug('[WS] Disconnected:', { code: event.code, reason: event.reason });
        if (!isCurrent) return;
        setConnectionStatus('disconnected');
      };
    }, 0);

    return () => {
      isCurrent = false;
      window.clearTimeout(connectTimer);
      console.debug('[WS] Cleaning up connection for user', userId);
      if (socket) {
        if (wsRef.current === socket) {
          wsRef.current = null;
        }
        socket.close(1000, 'Component cleanup');
      }
    };
  }, [userId]);

  const sendJson = useCallback((payload: Record<string, unknown>): boolean => {
    const socket = wsRef.current;
    if (!socket || socket.readyState !== WebSocket.OPEN) {
      console.debug('[WS] Cannot send payload; socket is not open:', payload);
      return false;
    }

    console.debug('[WS] Sending payload:', payload);
    socket.send(JSON.stringify(payload));
    return true;
  }, []);

  return {
    connectionStatus,
    onlineUserIds,
    sendJson,
  };
}
