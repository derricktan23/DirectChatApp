import React, { useEffect, useState } from 'react';
import { listUsers } from '../api/client';
import { User } from '../types/user';

interface UserDirectoryProps {
  currentUser: User;
  selectedUser: User | null;
  onlineUserIds: number[];
  onSelectUser: (user: User) => void;
}

export const UserDirectory: React.FC<UserDirectoryProps> = ({
  currentUser,
  selectedUser,
  onlineUserIds,
  onSelectUser,
}) => {
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const fetchDirectory = async () => {
    try {
      setLoading(true);
      setError(null);
      const allUsers = await listUsers();
      // Exclude the currently logged-in user from the directory
      const otherUsers = allUsers.filter((u) => u.id !== currentUser.id);
      setUsers(otherUsers);
    } catch (err: unknown) {
      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError('Failed to load user directory');
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDirectory();
  }, [currentUser.id]);

  return (
    <aside className="directory-sidebar">
      <div className="directory-header">
        <h2>Contacts</h2>
        <button
          type="button"
          className="btn-secondary"
          onClick={fetchDirectory}
          title="Refresh contacts"
        >
          ↻
        </button>
      </div>

      {loading && <div className="empty-directory">Loading contacts...</div>}
      {error && <div className="error-banner" style={{ margin: '12px' }}>{error}</div>}

      {!loading && !error && users.length === 0 && (
        <div className="empty-directory">
          No other users found. Register another user to start a conversation!
        </div>
      )}

      {!loading && (
        <ul className="user-list">
          {users.map((user) => {
            const isSelected = selectedUser?.id === user.id;
            const isOnline = onlineUserIds.includes(user.id);
            return (
              <li
                key={user.id}
                className={`user-item ${isSelected ? 'selected' : ''}`}
                onClick={() => onSelectUser(user)}
              >
                <div>
                  <div className="user-display-name">{user.display_name}</div>
                  <div className="user-username">@{user.username}</div>
                </div>
                <span
                  className={`status-dot ${isOnline ? 'online' : 'offline'}`}
                  title={isOnline ? 'Online' : 'Offline'}
                  aria-label={isOnline ? 'Online' : 'Offline'}
                />
              </li>
            );
          })}
        </ul>
      )}
    </aside>
  );
};
