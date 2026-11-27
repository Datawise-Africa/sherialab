import { createSlice } from '@reduxjs/toolkit';
import type { PayloadAction } from '@reduxjs/toolkit';
import { useAppDispatch, useAppSelector } from '~/store/hooks';

/**
 * Extend this interface via declaration merging to get type-safe modal data.
 *
 * @example
 * declare module '~/store/slices/modal-slice' {
 *   interface ModalRegistry {
 *     deleteProduct: { id: number; name: string };
 *   }
 * }
 */

export interface ModalRegistry {}

type ModalKey = string;

export interface ModalEntry {
  isOpen: boolean;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  data: any;
}

export interface ModalState {
  modals: Record<ModalKey, ModalEntry>;
}

const initialState: ModalState = {
  modals: {},
};

export const modalSlice = createSlice({
  name: 'modals',
  initialState,
  reducers: {
    openModal: (
      state,
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      action: PayloadAction<{ key: ModalKey; data?: any }>
    ) => {
      state.modals[action.payload.key] = {
        isOpen: true,
        data: action.payload.data ?? null,
      };
    },
    closeModal: (state, action: PayloadAction<ModalKey>) => {
      if (state.modals[action.payload]) {
        state.modals[action.payload].isOpen = false;
      }
    },
    toggleModal: (
      state,
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      action: PayloadAction<{ key: ModalKey; data?: any }>
    ) => {
      const modal = state.modals[action.payload.key];
      state.modals[action.payload.key] = {
        isOpen: modal ? !modal.isOpen : true,
        data: action.payload.data ?? modal?.data ?? null,
      };
    },
  },
});

export const { openModal, closeModal, toggleModal } = modalSlice.actions;
export default modalSlice.reducer;

/**
 * Type-safe modal hook: useAppModal<T>('key')
 */
export function useAppModal<K extends keyof ModalRegistry>(key: K) {
  type Data = ModalRegistry[K];

  const dispatch = useAppDispatch();
  const modal = useAppSelector((state) => state.modals.modals[key as string]);

  return {
    isOpen: modal?.isOpen ?? false,
    data: (modal?.data ?? null) as Data | null,
    open: (data?: Data) => dispatch(openModal({ key: key as string, data })),
    close: () => dispatch(closeModal(key as string)),
    toggle: (data?: Data) =>
      dispatch(toggleModal({ key: key as string, data })),
  };
}
