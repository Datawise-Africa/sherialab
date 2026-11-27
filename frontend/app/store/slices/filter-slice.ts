import { createSlice } from '@reduxjs/toolkit';
import type { PayloadAction } from '@reduxjs/toolkit';
import { useAppDispatch, useAppSelector } from '~/store/hooks';

export type FilterValue = string | number | boolean | string[] | null;

export interface FilterState {
  filters: Record<string, Record<string, FilterValue>>;
}

const initialState: FilterState = {
  filters: {},
};

export const filterSlice = createSlice({
  name: 'filters',
  initialState,
  reducers: {
    setFilter: (
      state,
      action: PayloadAction<{ key: string; field: string; value: FilterValue }>
    ) => {
      const { key, field, value } = action.payload;
      if (!state.filters[key]) {
        state.filters[key] = {};
      }
      state.filters[key][field] = value;
    },
    clearFilter: (
      state,
      action: PayloadAction<{ key: string; field: string }>
    ) => {
      const { key, field } = action.payload;
      if (state.filters[key]) {
        delete state.filters[key][field];
      }
    },
    resetFilters: (state, action: PayloadAction<string>) => {
      delete state.filters[action.payload];
    },
  },
});

export const { setFilter, clearFilter, resetFilters } = filterSlice.actions;
export default filterSlice.reducer;

/**
 * Scoped filter hook: useAppFilter('products')
 * Returns the current filter state for the given key + dispatchers.
 */
export function useAppFilter(key: string) {
  const dispatch = useAppDispatch();
  const filters = useAppSelector((state) => state.filters.filters[key] ?? {});

  const set = (field: string, value: FilterValue) =>
    dispatch(setFilter({ key, field, value }));
  const clear = (field: string) => dispatch(clearFilter({ key, field }));
  const reset = () => dispatch(resetFilters(key));

  return { filters, set, clear, reset };
}
