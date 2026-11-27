import { createSlice } from '@reduxjs/toolkit';
import type { PayloadAction } from '@reduxjs/toolkit';

export interface ThemeState {
  darkMode: boolean;
  primaryHue: number;
  borderRadius: number;
  fontSans: string;
  fontMono: string;
}

const initialState: ThemeState = {
  darkMode: false,
  primaryHue: 160,
  borderRadius: 0.5,
  fontSans: 'Inter',
  fontMono: 'JetBrains Mono',
};

export const themeSlice = createSlice({
  name: 'theme',
  initialState,
  reducers: {
    toggleDarkMode: (state) => {
      state.darkMode = !state.darkMode;
    },
    setDarkMode: (state, action: PayloadAction<boolean>) => {
      state.darkMode = action.payload;
    },
    setPrimaryHue: (state, action: PayloadAction<number>) => {
      state.primaryHue = action.payload;
    },
    setBorderRadius: (state, action: PayloadAction<number>) => {
      state.borderRadius = action.payload;
    },
    setFontSans: (state, action: PayloadAction<string>) => {
      state.fontSans = action.payload;
    },
    setFontMono: (state, action: PayloadAction<string>) => {
      state.fontMono = action.payload;
    },
    resetTheme: () => initialState,
  },
});

export const {
  toggleDarkMode,
  setDarkMode,
  setPrimaryHue,
  setBorderRadius,
  setFontSans,
  setFontMono,
  resetTheme,
} = themeSlice.actions;
export default themeSlice.reducer;
