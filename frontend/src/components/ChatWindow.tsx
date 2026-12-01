import React, { useEffect, useRef, useState } from 'react';
import { ConnectionStatus } from '../hooks/useWebSocket';
import { ChatMessage } from '../types/message';
import { getInitials, User } from '../types/user';

interface ChatWindowProps {
  currentUser: User;
  recipient: User;
  isRecipientOnline: boolean;
  connectionStatus: ConnectionStatus;
  messages: ChatMessage[];
  error: string | null;
  onSendMessage: (content: string) => void;
}

export const ChatWindow: React.FC<ChatWindowProps> = ({
  currentUser,
  recipient,
  isRecipientOnline,
  connectionStatus,
  messages,
  error,
  onSendMessage,
}) => {
  const [draft, setDraft] = useState('');
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length, recipient.id]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = draft.trim();
    if (!trimmed) return;
    onSendMessage(trimmed);
    setDraft('');
  };

  return (
    <section className="chat-window">
      <div className="chat-header">
        <div className="chat-header-user">
          <div className="avatar-circle">{getInitials(recipient.display_name)}</div>
          <div>
            <div className="chat-header-name">
              {recipient.display_name}{' '}
              <span
                className={`status-dot ${isRecipientOnline ? 'online' : 'offline'}`}
                title={isRecipientOnline ? 'Online' : 'Offline'}
              />
            </div>
            <div className="chat-header-handle">
              @{recipient.username} · {isRecipientOnline ? 'Online' : 'Offline'}
            </div>
          </div>
        </div>
      </div>

      {error && <div className="error-banner" style={{ margin: '12px 16px 0' }}>{error}</div>}

      <div className="chat-messages">
        {messages.length === 0 ? (
          <div className="chat-empty">
            No messages yet. Say hello to {recipient.display_name}!
          </div>
        ) : (
          messages.map((msg) => {
            const isOutgoing = msg.sender_id === currentUser.id;
            const timeLabel = new Date(msg.created_at).toLocaleTimeString([], {
              hour: '2-digit',
              minute: '2-digit',
            });
            return (
              <div
                key={msg.id}
                className={`message-row ${isOutgoing ? 'outgoing' : 'incoming'}`}
              >
                <div className={`message-bubble ${isOutgoing ? 'outgoing' : 'incoming'}`}>
                  <div className="message-content">{msg.content}</div>
                  <div className="message-meta">
                    <span>{timeLabel}</span>
                    {isOutgoing && (
                      <span className={`delivery-status ${msg.delivered ? 'delivered' : 'sent'}`}>
                        {' · '}
                        {msg.delivered ? 'Delivered' : 'Sent'}
                      </span>
                    )}
                  </div>
                </div>
              </div>
            );
          })
        )}
        <div ref={bottomRef} />
      </div>

      <form className="chat-input-bar" onSubmit={handleSubmit}>
        <input
          type="text"
          className="form-input"
          placeholder={`Message ${recipient.display_name}...`}
          value={draft}
          maxLength={2000}
          onChange={(e) => setDraft(e.target.value)}
          disabled={connectionStatus !== 'connected'}
        />
        <button
          type="submit"
          className="btn-send"
          disabled={connectionStatus !== 'connected' || !draft.trim()}
        >
          Send
        </button>
      </form>
    </section>
  );
};
