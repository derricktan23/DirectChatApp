import React, { useEffect, useState } from 'react';
import { listUsers } from '../api/client';
import { ConversationSummary } from '../types/message';
import { getInitials, User } from '../types/user';

interface UserDirectoryProps {
  currentUser: User;
  selectedUser: User | null;
  onlineUserIds: number[];
  conversations: ConversationSummary[];
  unreadCounts: Record<number, number>;
  onSelectUser: (user: User) => void;
}

export const UserDirectory: React.FC<UserDirectoryProps> = ({
  currentUser,
  selectedUser,
  onlineUserIds,
  conversations,
  unreadCounts,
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

  const convoByPeerId = new Map(conversations.map((c) => [c.id, c]));
  const convoOrder = new Map(conversations.map((c, idx) => [c.id, idx]));

  // Sort peers with recent conversations first, then remaining directory users
  const sortedUsers = [...users].sort((a, b) => {
    const idxA = convoOrder.get(a.id);
    const idxB = convoOrder.get(b.id);
    if (idxA !== undefined && idxB !== undefined) return idxA - idxB;
    if (idxA !== undefined) return -1;
    if (idxB !== undefined) return 1;
    return a.id - b.id;
  });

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
          {sortedUsers.map((user) => {
            const isSelected = selectedUser?.id === user.id;
            const isOnline = onlineUserIds.includes(user.id);
            const convo = convoByPeerId.get(user.id);
            const unread = isSelected
              ? 0
              : Math.max(unreadCounts[user.id] ?? 0, convo?.unread_count ?? 0);

            return (
              <li
                key={user.id}
                className={`user-item ${isSelected ? 'selected' : ''}`}
                onClick={() => onSelectUser(user)}
              >
                <div className="avatar-circle">{getInitials(user.display_name)}</div>
                <div className="user-item-info">
                  <div className="user-display-name">{user.display_name}</div>
                  <div className="user-username">
                    {convo ? convo.last_message : `@${user.username}`}
                  </div>
                </div>
                <div className="user-item-meta">
                  {unread > 0 && <span className="unread-badge">{unread}</span>}
                  <span
                    className={`status-dot ${isOnline ? 'online' : 'offline'}`}
                    title={isOnline ? 'Online' : 'Offline'}
                    aria-label={isOnline ? 'Online' : 'Offline'}
                  />
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </aside>
  );
};
