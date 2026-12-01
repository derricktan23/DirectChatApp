export interface User {
  id: number;
  username: string;
  display_name: string;
  created_at: string;
}

export interface UserCreatePayload {
  username: string;
  display_name: string;
}

export interface UserLoginPayload {
  username: string;
}

export interface ApiError {
  detail: string;
}

export function getInitials(displayName: string): string {
  const parts = displayName.trim().split(/\s+/);
  if (parts.length === 0 || !parts[0]) return '?';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}
