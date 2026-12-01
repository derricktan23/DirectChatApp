export interface ChatMessage {
  id: number;
  sender_id: number;
  recipient_id: number;
  room_id: string;
  content: string;
  delivered: boolean;
  created_at: string;
}

export interface ConversationSummary {
  id: number;
  username: string;
  display_name: string;
  last_message: string;
  last_message_at: string;
  unread_count: number;
}

export type WsServerEvent =
  | {
      type: 'presence';
      user_id: number;
      status: 'online' | 'offline';
      online_users: number[];
    }
  | {
      type: 'message';
      message: ChatMessage;
    }
  | {
      type: 'ack';
      client_msg_id?: string | null;
      message: ChatMessage;
    }
  | {
      type: 'delivered';
      message_ids: number[];
    }
  | {
      type: 'error';
      detail: string;
    }
  | {
      type: 'echo';
      content: string;
    };

export function makeRoomId(userA: number, userB: number): string {
  return `${Math.min(userA, userB)}:${Math.max(userA, userB)}`;
}
