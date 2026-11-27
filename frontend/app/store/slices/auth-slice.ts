/**
 * Who is signed in, as far as the client is concerned.
 *
 * No tokens live here any more. They sit in an httpOnly cookie the browser
 * cannot read, and the server attaches them when it proxies to Django — so
 * this slice holds identity for rendering (which nav, whose email, which
 * dashboard), not credentials.
 *
 * `isAuthenticated` is therefore derived from having a user, not from holding
 * a token: the client can no longer see the thing that makes a request work,
 * only who the server says it is talking to.
 */

import { createSlice } from '@reduxjs/toolkit';
import type { PayloadAction } from '@reduxjs/toolkit';
import type { User } from '~/lib/schema/auth.schema';

export interface AuthState {
  user: User | null;
  isAuthenticated: boolean;
}

const initialState: AuthState = {
  user: null,
  isAuthenticated: false,
};

export const authSlice = createSlice({
  name: 'auth',
  initialState,
  reducers: {
    setAuth: (state, action: PayloadAction<{ user: User }>) => {
      state.user = action.payload.user;
      state.isAuthenticated = true;
    },
    /**
     * Adopt the session the server rendered with.
     *
     * The cookie is the source of truth, so this runs on every load: it is
     * also how a session that ended server-side (refresh expired, signed out
     * in another tab) clears a stale client state that redux-persist restored.
     */
    hydrateSession: (state, action: PayloadAction<User | null>) => {
      state.user = action.payload;
      state.isAuthenticated = action.payload !== null;
    },
    updateUser: (state, action: PayloadAction<User>) => {
      state.user = action.payload;
    },
    clearAuth: (state) => {
      state.user = null;
      state.isAuthenticated = false;
    },
  },
});

export const { setAuth, hydrateSession, updateUser, clearAuth } =
  authSlice.actions;
export default authSlice.reducer;
