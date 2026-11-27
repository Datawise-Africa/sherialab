/**
 * Auth React Query mutation hooks.
 */

import { useMutation, useQueryClient } from '@tanstack/react-query';
import axios from 'axios';
import { authClient } from '~/lib/api/client';
import { getApiErrorMessage } from '~/lib/api/errors';
import type {
  RawUser,
  ChangeEmailData,
  ChangePasswordData,
  ForgotPasswordData,
  ProfileUpdateData,
  RegisterData,
  RegisterResponse,
  ResendVerificationData,
  ResetPasswordData,
  UserPayload,
  VerifyEmailData,
} from '~/lib/schema/auth.schema';
import { normalizeUser } from '~/lib/schema/auth.schema';

/**
 * Thrown when the backend rejects login because the account's email is not
 * yet verified. Callers (login page) can catch this and redirect to the
 * verify-email screen with the email pre-filled.
 */
export class EmailNotVerifiedError extends Error {
  email: string;
  constructor(email: string, message = 'Please verify your email first.') {
    super(message);
    this.name = 'EmailNotVerifiedError';
    this.email = email;
  }
}
import { useAppDispatch } from '~/store/hooks';
import { setAuth, clearAuth } from '~/store/slices/auth-slice';
import { authKeys } from './query-keys';

type SessionIntent = 'login' | 'verify' | 'reset' | 'activate';

/**
 * Start a session through our own server rather than Django.
 *
 * The response carries the user and nothing else — the tokens stop at the
 * server and go into an httpOnly cookie, so there is nothing here for a script
 * on the page to steal.
 */
async function startSession(
  intent: SessionIntent,
  credentials: Record<string, unknown>
) {
  const response = await axios.post<{ user?: RawUser; detail?: string }>(
    '/session',
    { intent, ...credentials },
    { withCredentials: true }
  );
  return response.data;
}

export const useRegisterMutation = () => {
  return useMutation({
    mutationFn: async (data: RegisterData) => {
      try {
        const response = await authClient.post<RegisterResponse>(
          '/auth/register/',
          {
            email: data.email,
            password: data.password,
            profile: {
              first_name: data.firstName,
              last_name: data.lastName,
            },
          }
        );
        return response.data;
      } catch (error) {
        if (axios.isAxiosError(error) && error.response?.status === 409) {
          throw new Error('An account with this email already exists.');
        }
        // The backend may return 400 with a field-level "email already exists" too.
        if (axios.isAxiosError(error) && error.response?.status === 400) {
          const data = error.response.data as
            | { email?: string[]; detail?: string }
            | undefined;
          if (data?.email?.[0]) {
            throw new Error(data.email[0]);
          }
        }
        throw new Error(
          getApiErrorMessage(error, 'Registration failed. Please try again.')
        );
      }
    },
  });
};

export const useLoginMutation = () => {
  const dispatch = useAppDispatch();

  return useMutation({
    mutationFn: async (data: { email: string; password: string }) => {
      try {
        return await startSession('login', data);
      } catch (error) {
        if (axios.isAxiosError(error)) {
          const status = error.response?.status;
          const body = error.response?.data as
            | { code?: string; email?: string; detail?: string }
            | undefined;

          // Backend signals "verify your email" with 403 + code='email_not_verified'.
          if (status === 403 && body?.code === 'email_not_verified') {
            throw new EmailNotVerifiedError(body.email ?? data.email);
          }
          if (status === 400 || status === 401 || status === 404) {
            throw new Error('Invalid email or password.');
          }
        }
        throw new Error(
          getApiErrorMessage(error, 'Login failed. Please try again.')
        );
      }
    },
    onSuccess: (data) => {
      if (data.user) dispatch(setAuth({ user: normalizeUser(data.user) }));
    },
  });
};

export const useLogoutMutation = () => {
  const dispatch = useAppDispatch();

  return useMutation({
    mutationFn: async () => {
      // The session lives in a cookie only the server can clear, so signing
      // out is a request now, not a local state change. Clearing the slice
      // alone would leave the cookie valid — the next page load would read it
      // and sign the person straight back in.
      await axios.delete('/session', { withCredentials: true });
    },
    onSuccess: () => {
      dispatch(clearAuth());
    },
  });
};

export const useForgotPassword = () => {
  return useMutation({
    mutationFn: async (data: ForgotPasswordData) => {
      try {
        await authClient.post('/auth/forgot-password/', data);
      } catch (error) {
        throw new Error(
          getApiErrorMessage(
            error,
            'Could not send reset code. Please try again.'
          )
        );
      }
    },
  });
};

/**
 * Reset and verify both end with the API handing back a session, because the
 * OTP that got the user here is the same proof login asks for. Establishing it
 * is what stops these flows dead-ending at a login form (A1/X5).
 */
export const useResetPassword = () => {
  const dispatch = useAppDispatch();

  return useMutation({
    mutationFn: async (data: ResetPasswordData) => {
      try {
        return await startSession('reset', data);
      } catch (error) {
        throw new Error(
          getApiErrorMessage(
            error,
            'Could not reset password. The code may be invalid or expired.'
          )
        );
      }
    },
    onSuccess: (data) => {
      if (data?.user) dispatch(setAuth({ user: normalizeUser(data.user) }));
    },
  });
};

export const useVerifyEmail = () => {
  const dispatch = useAppDispatch();

  return useMutation({
    mutationFn: async (data: VerifyEmailData) => {
      try {
        return await startSession('verify', data);
      } catch (error) {
        throw new Error(
          getApiErrorMessage(
            error,
            'Verification failed. The code may be invalid or expired.'
          )
        );
      }
    },
    onSuccess: (data) => {
      // An already-verified account gets a plain `detail` and no session; that
      // is not an error, it just means there is nothing to sign in with here.
      if (data?.user) dispatch(setAuth({ user: normalizeUser(data.user) }));
    },
  });
};

export const useResendVerification = () => {
  return useMutation({
    mutationFn: async (data: ResendVerificationData) => {
      try {
        await authClient.post('/auth/resend-verification/', data);
      } catch (error) {
        throw new Error(
          getApiErrorMessage(
            error,
            'Could not resend the code. Please try again.'
          )
        );
      }
    },
  });
};

export const useUpdateProfileMutation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (data: ProfileUpdateData) => {
      try {
        const response = await authClient.patch<UserPayload>('/auth/profile/', {
          profile: {
            first_name: data.first_name,
            last_name: data.last_name,
          },
        });
        return normalizeUser(response.data);
      } catch (error) {
        throw new Error(getApiErrorMessage(error, 'Failed to update profile'));
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: authKeys.me() });
    },
  });
};

export const useChangeEmailMutation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (data: ChangeEmailData) => {
      try {
        await authClient.post('/auth/change-email/', data);
      } catch (error) {
        throw new Error(getApiErrorMessage(error, 'Failed to change email'));
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: authKeys.me() });
    },
  });
};

export const useChangePasswordMutation = () => {
  return useMutation({
    mutationFn: async (data: ChangePasswordData) => {
      try {
        await authClient.post('/auth/change-password/', data);
      } catch (error) {
        throw new Error(getApiErrorMessage(error, 'Failed to change password'));
      }
    },
  });
};
