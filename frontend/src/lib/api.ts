import axios from 'axios'

export const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL,
  // Send/receive the httpOnly refresh cookie (set by /auth/login, read by
  // /auth/refresh). Requires the backend CORS allowlist + allow_credentials.
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
})