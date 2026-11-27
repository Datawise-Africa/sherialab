import { combineReducers, configureStore } from '@reduxjs/toolkit';
import type { Persistor, PersistedState } from 'redux-persist';
import {
  createMigrate,
  createTransform,
  persistReducer,
  persistStore,
} from 'redux-persist';
import { storage } from './storage';
import authReducer from './slices/auth-slice';
import themeReducer from './slices/theme-slice';
import filterReducer from './slices/filter-slice';
import modalReducer from './slices/modal-slice';
import chatReducer from './slices/chat-slice';
import tableFiltersReducer from './slices/table-filters-slice';

const rootReducer = combineReducers({
  auth: authReducer,
  theme: themeReducer,
  filters: filterReducer,
  modals: modalReducer,
  tableFilters: tableFiltersReducer,
  chat: chatReducer,
});

type LegacyAuthUser = {
  id?: string | number;
  email?: string;
  first_name?: string;
  last_name?: string;
  profile?: {
    first_name?: string;
    last_name?: string;
  };
  // Everything else the stored user carries — `account_type`, `is_superuser`,
  // `is_verified`. Named loosely because the migration must not need to know
  // the full shape in order to preserve it.
  [key: string]: unknown;
};

const migrations = {
  // Flattens the old nested `profile` into top-level names.
  //
  // This used to *rebuild* the user from four fields, which silently discarded
  // `account_type`, `is_superuser` and `is_verified`. Losing `account_type`
  // stripped the fallback that covers the gap before `/auth/profile/` answers,
  // so a rehydrated advocate read as a client. Losing `is_superuser` was worse:
  // `/auth/profile/` does not return it, so an administrator's Admin link
  // stayed missing until they logged out and back in. Spread first, correct
  // second — a migration should only change what it is for.
  1: (state: PersistedState) => {
    const s = state as
      | (PersistedState & { auth?: { user?: LegacyAuthUser } })
      | undefined;
    const user = s?.auth?.user;
    if (!s || !user) return state;
    const { profile, ...rest } = user;
    return {
      ...s,
      auth: {
        ...s.auth,
        user: {
          ...rest,
          id: String(user.id ?? ''),
          email: user.email ?? '',
          first_name: profile?.first_name ?? user.first_name ?? '',
          last_name: profile?.last_name ?? user.last_name ?? '',
        },
      },
    };
  },
};

const migrations2 = {
  ...migrations,
  // Tokens moved into an httpOnly cookie. Anything persisted before this
  // version still has `token` and `refreshToken` sitting in localStorage, and
  // leaving them there would mean the very thing the move was meant to stop —
  // a readable credential on disk — outliving the change. Dropped on load.
  2: (state: PersistedState) => {
    const s = state as
      | (PersistedState & {
          auth?: { token?: unknown; refreshToken?: unknown };
        })
      | undefined;
    if (!s?.auth) return state;
    const { token, refreshToken, ...auth } = s.auth;
    void token;
    void refreshToken;
    return { ...s, auth };
  },
};

const migrations3 = {
  ...migrations2,
  // Existing installations persisted chat settings before audience-aware
  // responses existed. Add the neutral default without discarding any of the
  // user's other saved preferences.
  3: (state: PersistedState) => {
    const s = state as
      | (PersistedState & {
          chat?: { config?: Record<string, unknown> };
        })
      | undefined;
    if (!s?.chat?.config) return state;
    return {
      ...s,
      chat: {
        ...s.chat,
        config: { audience: 'auto', ...s.chat.config },
      },
    };
  },
};

type PersistedChatState = {
  sessions?: { messages?: { streaming?: boolean }[] }[];
};

/** Drop `streaming` from every persisted message.
 *
 * `streaming` describes a request that is in flight right now — it is not a
 * property of the message, and it cannot survive a page load: the fetch that
 * would have cleared it died with the previous document. Persisting it meant a
 * turn interrupted by a closed tab, a dropped connection or a stalled stream
 * came back from localStorage still flagged, with nothing left running to ever
 * unset it. The bubble then read "Still writing…" forever, across refreshes.
 *
 * Scrubbed on the way in (so the flag never reaches disk) and on the way out
 * (so installations that already stored one recover on next load).
 */
const scrubStreamingFlags = (state: PersistedChatState): PersistedChatState => {
  if (!state?.sessions?.length) return state;
  return {
    ...state,
    sessions: state.sessions.map((session) =>
      session?.messages?.some((message) => message?.streaming)
        ? {
            ...session,
            messages: session.messages.map(({ streaming, ...message }) => {
              void streaming;
              return message;
            }),
          }
        : session
    ),
  };
};

type RootReducerState = ReturnType<typeof rootReducer>;

const streamingFlagTransform = createTransform<
  PersistedChatState,
  PersistedChatState,
  RootReducerState,
  RootReducerState
>(scrubStreamingFlags, scrubStreamingFlags, { whitelist: ['chat'] });

const persistConfig = {
  key: 'root',
  version: 3,
  storage,
  whitelist: ['auth', 'theme', 'chat'],
  transforms: [streamingFlagTransform],
  migrate: createMigrate(migrations3, { debug: false }),
};

const persistedReducer = persistReducer(persistConfig, rootReducer);

export const store = configureStore({
  reducer: persistedReducer,
  middleware: (getDefaultMiddleware) =>
    getDefaultMiddleware({
      serializableCheck: {
        ignoredActions: [
          'persist/PERSIST',
          'persist/REHYDRATE',
          'chat/sendMessage/rejected',
          'chat/createNewChat/rejected',
          'chat/loadConversations/rejected',
          'chat/deleteSession/rejected',
          'chat/streamMessage/pending',
          'chat/streamMessage/fulfilled',
          'chat/streamMessage/rejected',
        ],
      },
    }),
});

// Lazy persistor — created on first call so rehydration doesn't run at
// module-import time, which would cause SSR hydration mismatches (server
// renders with initial state while the client would already have the
// persisted state).
let _persistor: Persistor | null = null;

export function getPersistor(): Persistor {
  if (!_persistor) {
    _persistor = persistStore(store);
  }
  return _persistor;
}

export type AppStore = typeof store;
export type RootState = ReturnType<typeof rootReducer>;
export type AppDispatch = typeof store.dispatch;
