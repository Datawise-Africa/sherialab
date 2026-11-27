import { useEffect } from 'react';
import { useAppSelector } from '~/store/hooks';

/**
 * Syncs the Redux theme state to CSS custom properties and the `dark` class
 * on the document root. Must be rendered inside StoreProvider, client-side only.
 */
export function ThemeSynchronizer() {
  const { darkMode, primaryHue, borderRadius, fontSans, fontMono } =
    useAppSelector((state) => state.theme);

  useEffect(() => {
    const root = document.documentElement;

    if (darkMode) {
      root.classList.add('dark');
    } else {
      root.classList.remove('dark');
    }

    root.style.setProperty('--primary-hue', String(primaryHue));
    root.style.setProperty('--radius', `${borderRadius}rem`);
    root.style.setProperty('--font-sans', fontSans);
    root.style.setProperty('--font-mono', fontMono);
  }, [darkMode, primaryHue, borderRadius, fontSans, fontMono]);

  return null;
}
