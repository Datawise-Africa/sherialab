/**
 * Auth feature — public API.
 */

export * from './query-keys';
export { useUserProfileQuery } from './queries';
export { useAccountRole, type AccountRole } from './use-account-type';
export {
  useRegisterMutation,
  useLoginMutation,
  useLogoutMutation,
  useForgotPassword,
  useResetPassword,
  useVerifyEmail,
  useResendVerification,
  useUpdateProfileMutation,
  useChangeEmailMutation,
  useChangePasswordMutation,
  EmailNotVerifiedError,
} from './mutations';
export { useAuthStore } from '~/store/auth-store';
