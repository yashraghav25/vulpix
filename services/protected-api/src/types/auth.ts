import { Request } from 'express';

export interface User {
  uid: string;
  email?: string;
}

export interface AuthRequest extends Request {
  user?: User;
}

export interface ErrorResponse {
  error: string;
  message: string;
}
