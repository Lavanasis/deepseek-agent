export type Role = "admin" | "user";

export interface User {
  id: string;
  username: string;
  displayName: string;
  role: Role;
  avatarUrl?: string;
}

export interface Session {
  user: User;
  expiresAt: string;
}
