import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface AuthState {
  isAuthenticated: boolean;
  sessionToken: string | null;
  resumeId: string | null;
  login: (token: string, resumeId: string) => void;
  logout: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      isAuthenticated: false,
      sessionToken: null,
      resumeId: null,

      login: (token: string, resumeId: string) => {
        localStorage.setItem('session_token', token);
        set({
          isAuthenticated: true,
          sessionToken: token,
          resumeId: resumeId,
        });
      },

      logout: () => {
        localStorage.removeItem('session_token');
        set({
          isAuthenticated: false,
          sessionToken: null,
          resumeId: null,
        });
      },
    }),
    {
      name: 'auth-storage',
    }
  )
);
