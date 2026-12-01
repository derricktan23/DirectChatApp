import { ChatMessage, ConversationSummary } from '../types/message';
import { User, UserCreatePayload, UserLoginPayload } from '../types/user';

const API_BASE = '/api/v1';

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let errorMessage = `Request failed with status ${res.status}`;
    try {
      const err = await res.json();
      if (err.detail) {
        errorMessage = err.detail;
      }
    } catch {
      // response was not JSON
    }
    throw new Error(errorMessage);
  }
  return res.json();
}

export async function registerUser(payload: UserCreatePayload): Promise<User> {
  const res = await fetch(`${API_BASE}/users`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });
  return handleResponse<User>(res);
}

export async function loginUser(payload: UserLoginPayload): Promise<User> {
  const res = await fetch(`${API_BASE}/users/login`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });
  return handleResponse<User>(res);
}

export async function listUsers(): Promise<User[]> {
  const res = await fetch(`${API_BASE}/users`);
  return handleResponse<User[]>(res);
}

export async function getConversations(userId: number): Promise<ConversationSummary[]> {
  const res = await fetch(`${API_BASE}/conversations?user_id=${userId}`);
  return handleResponse<ConversationSummary[]>(res);
}

export async function getRoomMessages(
  userId: number,
  peerId: number,
): Promise<ChatMessage[]> {
  const res = await fetch(`${API_BASE}/messages/${peerId}?user_id=${userId}`);
  return handleResponse<ChatMessage[]>(res);
}
