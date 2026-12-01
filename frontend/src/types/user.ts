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
