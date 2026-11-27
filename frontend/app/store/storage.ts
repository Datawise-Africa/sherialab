import type { Storage } from 'redux-persist';

// SSR-safe storage: noop on the server, localStorage on the client
const noopStorage: Storage = {
  getItem: () => Promise.resolve(null),
  setItem: () => Promise.resolve(),
  removeItem: () => Promise.resolve(),
};

const localStorageWrapper: Storage = {
  getItem: (key) => Promise.resolve(localStorage.getItem(key)),
  setItem: (key, value) => Promise.resolve(localStorage.setItem(key, value)),
  removeItem: (key) => Promise.resolve(localStorage.removeItem(key)),
};

export const storage: Storage =
  typeof window !== 'undefined' ? localStorageWrapper : noopStorage;
