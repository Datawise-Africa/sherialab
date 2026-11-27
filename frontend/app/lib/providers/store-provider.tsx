import { useEffect, useState } from 'react';
import { Provider } from 'react-redux';
import { PersistGate } from 'redux-persist/lib/integration/react';
import type { Persistor } from 'redux-persist';
import type { ReactNode } from 'react';
import { store, getPersistor } from '~/store';
import { ThemeSynchronizer } from '~/store/theme-sync';

interface StoreProviderProps {
  children: ReactNode;
}

export function StoreProvider({ children }: StoreProviderProps) {
  // Create the persistor lazily after mount so that redux-persist
  // rehydration doesn't fire before React hydrates. This ensures the
  // client's first render uses the same initial state as the server.
  const [persistor, setPersistor] = useState<Persistor | null>(null);

  useEffect(() => {
    setPersistor(getPersistor());
  }, []);

  return (
    <Provider store={store}>
      {persistor ? (
        <PersistGate loading={null} persistor={persistor}>
          <ThemeSynchronizer />
          {children}
        </PersistGate>
      ) : (
        children
      )}
    </Provider>
  );
}
