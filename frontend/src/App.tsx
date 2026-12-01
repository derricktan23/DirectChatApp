import { useCallback, useEffect, useRef, useState } from 'react';
import { getConversations, getRoomMessages } from './api/client';
import { ChatWindow } from './components/ChatWindow';
import { LoginForm } from './components/LoginForm';
import { UserDirectory } from './components/UserDirectory';
import { useWebSocket } from './hooks/useWebSocket';
import {
  ChatMessage,
  ConversationSummary,
  makeRoomId,
  WsServerEvent,
} from './types/message';
import { getInitials, User } from './types/user';
import './styles.css';

export function App() {
  const [currentUser, setCurrentUser] = useState<User | null>(() => {
    const saved = localStorage.getItem('directchat_current_user');
    if (saved) {
      try {
        return JSON.parse(saved);
      } catch {
        return null;
      }
    }
    return null;
  });

  const [selectedUser, setSelectedUser] = useState<User | null>(null);
  const [messagesByRoom, setMessagesByRoom] = useState<Record<string, ChatMessage[]>>({});
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [unreadCounts, setUnreadCounts] = useState<Record<number, number>>({});
  const [chatError, setChatError] = useState<string | null>(null);
  const selectedUserIdRef = useRef<number | null>(null);
  const seenMessageIdsRef = useRef<Set<number>>(new Set());

  useEffect(() => {
    selectedUserIdRef.current = selectedUser?.id ?? null;
  }, [selectedUser]);

  const refreshConversations = useCallback(async (userId: number) => {
    try {
      const list = await getConversations(userId);
      setConversations(list);
    } catch (err) {
      console.debug('[API] Failed to load conversations:', err);
    }
  }, []);

  // Load sidebar conversation previews on login / refresh
  useEffect(() => {
    if (!currentUser) {
      setConversations([]);
      return;
    }
    refreshConversations(currentUser.id);
  }, [currentUser, refreshConversations]);

  const mergeMessages = useCallback((roomId: string, incomingList: ChatMessage[]) => {
    for (const m of incomingList) {
      seenMessageIdsRef.current.add(m.id);
    }
    // WHY: Merging and deduplicating by database message.id sorted ascending prevents
    // duplicate bubbles if REST history loading races with live WebSocket frames.
    setMessagesByRoom((prev) => {
      const byId = new Map<number, ChatMessage>();
      for (const m of prev[roomId] ?? []) {
        byId.set(m.id, m);
      }
      for (const m of incomingList) {
        byId.set(m.id, m);
      }
      const merged = Array.from(byId.values()).sort((a, b) => a.id - b.id);
      return { ...prev, [roomId]: merged };
    });
  }, []);

  const markMessagesDelivered = useCallback((messageIds: number[]) => {
    const idSet = new Set(messageIds);
    setMessagesByRoom((prev) => {
      let changed = false;
      const next: Record<string, ChatMessage[]> = {};

      for (const [roomId, msgs] of Object.entries(prev)) {
        let roomChanged = false;
        const updatedMsgs = msgs.map((m) => {
          if (idSet.has(m.id) && !m.delivered) {
            roomChanged = true;
            changed = true;
            return { ...m, delivered: true };
          }
          return m;
        });
        next[roomId] = roomChanged ? updatedMsgs : msgs;
      }

      return changed ? next : prev;
    });
  }, []);

  const handleWsEvent = useCallback(
    (event: WsServerEvent) => {
      if (event.type === 'message') {
        setChatError(null);
        const incoming = event.message;
        const isNewMessage = !seenMessageIdsRef.current.has(incoming.id);
        mergeMessages(incoming.room_id, [incoming]);

        if (
          isNewMessage &&
          incoming.sender_id !== currentUser?.id &&
          incoming.sender_id !== selectedUserIdRef.current
        ) {
          setUnreadCounts((prev) => ({
            ...prev,
            [incoming.sender_id]: (prev[incoming.sender_id] ?? 0) + 1,
          }));
        }

        if (currentUser) {
          refreshConversations(currentUser.id);
        }
      } else if (event.type === 'ack') {
        setChatError(null);
        mergeMessages(event.message.room_id, [event.message]);
        if (currentUser) {
          refreshConversations(currentUser.id);
        }
      } else if (event.type === 'delivered') {
        markMessagesDelivered(event.message_ids);
      } else if (event.type === 'error') {
        setChatError(event.detail);
      }
    },
    [currentUser, mergeMessages, markMessagesDelivered, refreshConversations],
  );

  const { connectionStatus, onlineUserIds, sendJson } = useWebSocket(
    currentUser?.id ?? null,
    handleWsEvent,
  );

  // Load saved 1-to-1 chat history when selecting a contact or reconnecting
  useEffect(() => {
    if (!currentUser || !selectedUser) return;
    let active = true;
    const roomId = makeRoomId(currentUser.id, selectedUser.id);

    getRoomMessages(currentUser.id, selectedUser.id)
      .then((history) => {
        if (!active) return;
        mergeMessages(roomId, history);
      })
      .catch((err) => {
        if (!active) return;
        console.debug('[API] Failed to load room history:', err);
      });

    return () => {
      active = false;
    };
  }, [currentUser, selectedUser, connectionStatus, mergeMessages]);

  const handleLoginSuccess = (user: User) => {
    setCurrentUser(user);
    localStorage.setItem('directchat_current_user', JSON.stringify(user));
  };

  const handleLogout = () => {
    setCurrentUser(null);
    setSelectedUser(null);
    setMessagesByRoom({});
    setConversations([]);
    setUnreadCounts({});
    seenMessageIdsRef.current.clear();
    setChatError(null);
    localStorage.removeItem('directchat_current_user');
  };

  const handleSendMessage = (content: string) => {
    if (!selectedUser) return;
    setChatError(null);
    const sent = sendJson({
      type: 'message',
      recipient_id: selectedUser.id,
      content,
      client_msg_id: `${Date.now()}`,
    });
    if (!sent) {
      setChatError('WebSocket is not connected. Please wait and try again.');
    }
  };

  if (!currentUser) {
    return <LoginForm onLoginSuccess={handleLoginSuccess} />;
  }

  const activeRoomId = selectedUser ? makeRoomId(currentUser.id, selectedUser.id) : null;
  const activeMessages = activeRoomId ? messagesByRoom[activeRoomId] ?? [] : [];

  return (
    <div className="app-container">
      <header className="app-header">
        <div className="brand-title">DirectChat</div>
        <div className="user-badge">
          <span className={`ws-status ws-${connectionStatus}`}>
            <span
              className={`status-dot ${connectionStatus === 'connected' ? 'online' : 'offline'}`}
            />
            {connectionStatus}
          </span>
          <div className="nav-user">
            <div className="avatar-circle avatar-sm">{getInitials(currentUser.display_name)}</div>
            <div>
              <span className="user-badge-name">{currentUser.display_name}</span>{' '}
              <span className="user-badge-handle">(@{currentUser.username})</span>
            </div>
          </div>
          <button type="button" className="btn-nav-signout" onClick={handleLogout}>
            Sign Out
          </button>
        </div>
      </header>

      <div className="main-layout">
        <UserDirectory
          currentUser={currentUser}
          selectedUser={selectedUser}
          onlineUserIds={onlineUserIds}
          conversations={conversations}
          unreadCounts={unreadCounts}
          onSelectUser={(user) => {
            setSelectedUser(user);
            setChatError(null);
            setUnreadCounts((prev) => {
              if (!prev[user.id]) return prev;
              const next = { ...prev };
              delete next[user.id];
              return next;
            });
          }}
        />
        {selectedUser ? (
          <ChatWindow
            currentUser={currentUser}
            recipient={selectedUser}
            isRecipientOnline={onlineUserIds.includes(selectedUser.id)}
            connectionStatus={connectionStatus}
            messages={activeMessages}
            error={chatError}
            onSendMessage={handleSendMessage}
          />
        ) : (
          <main className="chat-placeholder">
            <p>Select a contact from the left to start chatting.</p>
          </main>
        )}
      </div>
    </div>
  );
}

export default App;
