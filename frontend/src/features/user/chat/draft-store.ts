import { create } from "zustand";

interface DraftState {
  drafts: Record<string, string>;
  setDraft: (key: string, value: string) => void;
  clearDraft: (key: string) => void;
}

/** 按会话维度保存输入草稿，切换会话时不丢失。 */
export const useDraftStore = create<DraftState>((set) => ({
  drafts: {},
  setDraft: (key, value) =>
    set((state) => ({ drafts: { ...state.drafts, [key]: value } })),
  clearDraft: (key) =>
    set((state) => {
      const next = { ...state.drafts };
      delete next[key];
      return { drafts: next };
    }),
}));
