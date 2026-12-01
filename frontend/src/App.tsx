import { useState } from 'react';
import { LoginForm } from './components/LoginForm';
import { UserDirectory } from './components/UserDirectory';
import { useWebSocket } from './hooks/useWebSocket';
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
  const { connectionStatus, onlineUserIds } = useWebSocket(currentUser?.id ?? null);

  const handleLoginSuccess = (user: User) => {
    setCurrentUser(user);
    localStorage.setItem('relay_current_user', JSON.stringify(user));
  };

  const handleLogout = () => {
    setCurrentUser(null);
    setSelectedUser(null);
    localStorage.removeItem('relay_current_user');
  };

  if (!currentUser) {
    return <LoginForm onLoginSuccess={handleLoginSuccess} />;
  }

  return (
    <div className="app-container">
      <header className="app-header">
        <div className="brand-title">Relay</div>
        <div className="user-badge">
          <span className={`ws-status ws-${connectionStatus}`}>
            <span className={`status-dot ${connectionStatus === 'connected' ? 'online' : 'offline'}`} />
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
          onSelectUser={(user) => setSelectedUser(user)}
        />
        <main className="chat-placeholder">
          {selectedUser ? (
            <div>
              <h3>Chat with {selectedUser.display_name} (@{selectedUser.username})</h3>
              <p style={{ marginTop: '8px' }}>Real-time messaging will be activated in Stage 5.</p>
            </div>
          ) : (
            <p>Select a contact from the left to start chatting.</p>
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
