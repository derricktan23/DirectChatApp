import { useCallback, useState } from 'react';
import { ChatWindow } from './components/ChatWindow';
import { LoginForm } from './components/LoginForm';
import { UserDirectory } from './components/UserDirectory';
import { useWebSocket } from './hooks/useWebSocket';
import { ChatMessage, makeRoomId, WsServerEvent } from './types/message';
import { User } from './types/user';
import './styles.css';

export function App() {
  const [currentUser, setCurrentUser] = useState<User | null>(() => {
    const saved = localStorage.getItem('relay_current_user');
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
  const [chatError, setChatError] = useState<string | null>(null);

  const upsertMessage = useCallback((msg: ChatMessage) => {
    setMessagesByRoom((prev) => {
      const existing = prev[msg.room_id] ?? [];
      const idx = existing.findIndex((m) => m.id === msg.id);
      if (idx >= 0) {
        const updated = [...existing];
        updated[idx] = msg;
        return { ...prev, [msg.room_id]: updated };
      }
      return { ...prev, [msg.room_id]: [...existing, msg] };
    });
  }, []);

  const handleWsEvent = useCallback(
    (event: WsServerEvent) => {
      if (event.type === 'message' || event.type === 'ack') {
        setChatError(null);
        upsertMessage(event.message);
      } else if (event.type === 'error') {
        setChatError(event.detail);
      }
    },
    [upsertMessage],
  );

  const { connectionStatus, onlineUserIds, sendJson } = useWebSocket(
    currentUser?.id ?? null,
    handleWsEvent,
  );

  const handleLoginSuccess = (user: User) => {
    setCurrentUser(user);
    localStorage.setItem('relay_current_user', JSON.stringify(user));
  };

  const handleLogout = () => {
    setCurrentUser(null);
    setSelectedUser(null);
    setMessagesByRoom({});
    setChatError(null);
    localStorage.removeItem('relay_current_user');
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
        <div className="brand-title">Relay</div>
        <div className="user-badge">
          <span className={`ws-status ws-${connectionStatus}`}>
            <span
              className={`status-dot ${connectionStatus === 'connected' ? 'online' : 'offline'}`}
            />
            {connectionStatus}
          </span>
          <div>
            <span className="user-badge-name">{currentUser.display_name}</span>{' '}
            <span className="user-badge-handle">(@{currentUser.username})</span>
          </div>
          <button type="button" className="btn-secondary" onClick={handleLogout}>
            Sign Out
          </button>
        </div>
      </header>

      <div className="main-layout">
        <UserDirectory
          currentUser={currentUser}
          selectedUser={selectedUser}
          onlineUserIds={onlineUserIds}
          onSelectUser={(user) => {
            setSelectedUser(user);
            setChatError(null);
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
