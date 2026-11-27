import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router';
import {
  Mail,
  User,
  Lock,
  AlertCircle,
  CheckCircle,
  Loader2,
} from 'lucide-react';
import { Protect } from '~/components/auth/protect';
import { Button } from '~/components/ui/button';
import { Input } from '~/components/ui/input';
import { PasswordInput } from '~/components/ui/password-input';
import { Card, CardContent, CardHeader, CardTitle } from '~/components/ui/card';
import {
  useAuthStore,
  useLogoutMutation,
  useUserProfileQuery,
  useUpdateProfileMutation,
  useChangeEmailMutation,
  useChangePasswordMutation,
} from '~/features/auth';
import { generateSEOTags } from '~/lib/utils/seo';
import { requireSession } from '~/lib/auth/middleware.server';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '~/components/ui/alert-dialog';

export function meta() {
  return generateSEOTags({
    title: 'My Profile',
    description: 'Manage your Sheria Lab account settings and preferences.',
  });
}

function UserProfileContent() {
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);
  const updateUser = useAuthStore((state) => state.updateUser);
  const logout = useAuthStore((state) => state.clearAuth);
  const logoutMutation = useLogoutMutation();

  const profileQuery = useUserProfileQuery(!!user);
  const updateProfileMutation = useUpdateProfileMutation();
  const changeEmailMutation = useChangeEmailMutation();
  const changePasswordMutation = useChangePasswordMutation();

  const isProfileLoading = profileQuery.isLoading;

  // Sync fresh profile data to auth store
  useEffect(() => {
    if (profileQuery.data) {
      updateUser(profileQuery.data);
    }
  }, [profileQuery.data, updateUser]);

  // Redirect if not authenticated
  useEffect(() => {
    if (!user) {
      navigate('/login');
    }
  }, [user, navigate]);

  const [activeTab, setActiveTab] = useState<'profile' | 'email' | 'password'>(
    'profile'
  );
  const isLoading =
    updateProfileMutation.isPending ||
    changeEmailMutation.isPending ||
    changePasswordMutation.isPending;
  const [message, setMessage] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);

  const [profileForm, setProfileForm] = useState({
    first_name: user?.first_name || '',
    last_name: user?.last_name || '',
  });

  useEffect(() => {
    setProfileForm({
      first_name: user?.first_name || '',
      last_name: user?.last_name || '',
    });
  }, [user]);

  const [emailForm, setEmailForm] = useState({
    new_email: '',
    confirm_email: '',
    password: '',
  });

  const [passwordForm, setPasswordForm] = useState({
    old_password: '',
    new_password: '',
    confirm_password: '',
  });

  const handleProfileUpdate = (e: React.FormEvent) => {
    e.preventDefault();
    setMessage(null);

    updateProfileMutation.mutate(profileForm, {
      onSuccess: (updatedUser) => {
        updateUser(updatedUser);
        setMessage({ type: 'success', text: 'Profile updated successfully!' });
      },
      onError: (error) => {
        setMessage({
          type: 'error',
          text:
            error instanceof Error ? error.message : 'Failed to update profile',
        });
      },
    });
  };

  const handleEmailUpdate = (e: React.FormEvent) => {
    e.preventDefault();

    if (emailForm.new_email !== emailForm.confirm_email) {
      setMessage({ type: 'error', text: 'Email addresses do not match' });
      return;
    }

    setMessage(null);

    const newEmail = emailForm.new_email;

    changeEmailMutation.mutate(
      { new_email: newEmail, password: emailForm.password },
      {
        onSuccess: () => {
          if (user) {
            updateUser({ ...user, email: newEmail });
          }
          setMessage({
            type: 'success',
            text: 'We have successfully changed your email.',
          });
          setEmailForm({ new_email: '', confirm_email: '', password: '' });
        },
        onError: (error) => {
          setMessage({
            type: 'error',
            text:
              error instanceof Error ? error.message : 'Failed to change email',
          });
        },
      }
    );
  };

  const handlePasswordUpdate = (e: React.FormEvent) => {
    e.preventDefault();

    if (passwordForm.new_password !== passwordForm.confirm_password) {
      setMessage({ type: 'error', text: 'New passwords do not match' });
      return;
    }

    if (passwordForm.new_password.length < 8) {
      setMessage({
        type: 'error',
        text: 'Password must be at least 8 characters',
      });
      return;
    }

    setMessage(null);

    changePasswordMutation.mutate(
      {
        old_password: passwordForm.old_password,
        new_password: passwordForm.new_password,
        confirm_password: passwordForm.confirm_password,
      },
      {
        onSuccess: () => {
          setMessage({
            type: 'success',
            text: 'Password changed successfully!',
          });
          setPasswordForm({
            old_password: '',
            new_password: '',
            confirm_password: '',
          });
        },
        onError: (error) => {
          setMessage({
            type: 'error',
            text:
              error instanceof Error
                ? error.message
                : 'Failed to change password',
          });
        },
      }
    );
  };

  const handleLogout = async () => {
    // Through the mutation so the server clears the cookie; clearing local
    // state alone leaves a session the next page load picks straight back up.
    await logoutMutation.mutateAsync().catch(() => {
      // A failed request must not strand someone signed in on this device.
    });
    logout();
    navigate('/');
  };

  if (!user) {
    return null;
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-brand-50 via-white to-lime-50 text-brand-950 flex flex-col">
      <div className="flex-1 max-w-7xl mx-auto w-full px-4 sm:px-6 lg:px-8 py-12">
        <div className="grid grid-cols-1 gap-8">
          {/* Header */}
          <div>
            <h1 className="text-4xl font-light text-brand-950">
              My <span className="font-bold">Profile</span>
            </h1>
            <p className="text-brand-900/65 mt-2">
              Manage your account settings and preferences
            </p>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">
            {/* Sidebar Navigation */}
            <div className="lg:col-span-1">
              <div className="space-y-2 sticky top-24">
                {[
                  { id: 'profile', label: 'Profile Information' },
                  { id: 'email', label: 'Change Email' },
                  { id: 'password', label: 'Change Password' },
                ].map((tab) => (
                  <button
                    key={tab.id}
                    onClick={() =>
                      setActiveTab(tab.id as 'profile' | 'email' | 'password')
                    }
                    className={`w-full text-left px-4 py-3 rounded-lg font-medium transition-all duration-300 ${
                      activeTab === tab.id
                        ? 'bg-brand-600 text-white shadow-lg shadow-brand-900/15'
                        : 'text-brand-900/65 hover:text-brand-950 hover:bg-brand-900/5'
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
                {/* Signing out is not a settings tab. It sat in this list
                    styled like one, so a stray click one row below "Change
                    Password" ended the session with no confirmation (PR1).
                    Below the rail, visually separated, and it asks first. */}
                <div className="my-4 border-t border-brand-800/10"></div>
                <AlertDialog>
                  <AlertDialogTrigger asChild>
                    <button className="w-full rounded-lg px-4 py-3 text-left font-medium text-red-700 transition-colors duration-200 hover:bg-red-50">
                      Sign out
                    </button>
                  </AlertDialogTrigger>
                  <AlertDialogContent>
                    <AlertDialogHeader>
                      <AlertDialogTitle>Sign out?</AlertDialogTitle>
                      <AlertDialogDescription>
                        You will need to sign in again to reach your requests,
                        messages and saved work on this device.
                      </AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                      <AlertDialogCancel>Stay signed in</AlertDialogCancel>
                      <AlertDialogAction onClick={handleLogout}>
                        Sign out
                      </AlertDialogAction>
                    </AlertDialogFooter>
                  </AlertDialogContent>
                </AlertDialog>
              </div>
            </div>

            {/* Main Content */}
            <div className="lg:col-span-3 space-y-6">
              <Card className="bg-white/95 border-brand-800/10 backdrop-blur">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-brand-950">
                    <User className="h-5 w-5 text-brand-700" />
                    Current Profile
                  </CardTitle>
                </CardHeader>
                <CardContent className="grid gap-4 sm:grid-cols-2">
                  <div className="rounded-lg border border-brand-800/10 bg-brand-50/50 p-4">
                    <p className="text-xs uppercase tracking-wider text-brand-900/65">
                      Full Name
                    </p>
                    <p className="mt-2 text-sm font-medium text-brand-950">
                      {isProfileLoading
                        ? 'Loading...'
                        : [user.first_name, user.last_name]
                            .filter(Boolean)
                            .join(' ') || 'Not set'}
                    </p>
                  </div>
                  <div className="rounded-lg border border-brand-800/10 bg-brand-50/50 p-4">
                    <p className="text-xs uppercase tracking-wider text-brand-900/65">
                      Email
                    </p>
                    <p className="mt-2 text-sm font-medium text-brand-950 break-all">
                      {user.email}
                    </p>
                  </div>
                </CardContent>
              </Card>

              {/* Message Alert */}
              {message && (
                <div
                  className={`flex items-start gap-3 p-4 rounded-lg border ${
                    message.type === 'success'
                      ? 'bg-green-50 border-green-200 text-green-800'
                      : 'bg-red-50 border-red-200 text-red-800'
                  }`}
                >
                  {message.type === 'success' ? (
                    <CheckCircle className="h-5 w-5 mt-0.5 flex-shrink-0" />
                  ) : (
                    <AlertCircle className="h-5 w-5 mt-0.5 flex-shrink-0" />
                  )}
                  <p className="text-sm">{message.text}</p>
                </div>
              )}

              {/* Profile Information */}
              {activeTab === 'profile' && (
                <Card className="bg-white/95 border-brand-800/10 backdrop-blur">
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2 text-brand-950">
                      <User className="h-5 w-5 text-brand-700" />
                      Profile Information
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <form onSubmit={handleProfileUpdate} className="space-y-6">
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                        <div>
                          <label
                            htmlFor="first_name"
                            className="block text-sm font-medium text-brand-950/80 mb-2"
                          >
                            First Name
                          </label>
                          <Input
                            id="first_name"
                            type="text"
                            value={profileForm.first_name}
                            onChange={(e) =>
                              setProfileForm({
                                ...profileForm,
                                first_name: e.target.value,
                              })
                            }
                            // A name in a placeholder reads as a value that
                            // is already there — "John" beside "Not set" was
                            // the whole of PR2's confusion.
                            placeholder=""
                            className="border-brand-800/10 focus-visible:ring-brand-500/30 focus-visible:border-brand-500"
                          />
                        </div>
                        <div>
                          <label
                            htmlFor="last_name"
                            className="block text-sm font-medium text-brand-950/80 mb-2"
                          >
                            Last Name
                          </label>
                          <Input
                            id="last_name"
                            type="text"
                            value={profileForm.last_name}
                            onChange={(e) =>
                              setProfileForm({
                                ...profileForm,
                                last_name: e.target.value,
                              })
                            }
                            placeholder=""
                            className="border-brand-800/10 focus-visible:ring-brand-500/30 focus-visible:border-brand-500"
                          />
                        </div>
                      </div>

                      <div>
                        <p className="block text-sm font-medium text-brand-950/80 mb-2">
                          Email Address
                        </p>
                        <div className="px-3 py-2 border border-brand-800/10 rounded-lg bg-brand-50/50 flex items-center gap-2">
                          <Mail className="h-4 w-4 text-brand-900/65" />
                          <span className="text-sm text-brand-900/70">
                            {user.email}
                          </span>
                        </div>
                        <p className="text-xs text-brand-900/65 mt-2">
                          {
                            'To change your email, use the "Change Email" tab below'
                          }
                        </p>
                      </div>

                      <Button
                        type="submit"
                        disabled={isLoading}
                        className="w-full bg-brand-600 hover:bg-brand-500 text-white shadow-lg shadow-brand-900/15"
                      >
                        {isLoading ? (
                          <>
                            <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                            Updating...
                          </>
                        ) : (
                          'Update Profile'
                        )}
                      </Button>
                    </form>
                  </CardContent>
                </Card>
              )}

              {/* Change Email */}
              {activeTab === 'email' && (
                <Card className="bg-white/95 border-brand-800/10 backdrop-blur">
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2 text-brand-950">
                      <Mail className="h-5 w-5 text-brand-700" />
                      Change Email Address
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <form onSubmit={handleEmailUpdate} className="space-y-6">
                      <div>
                        <p className="block text-sm font-medium text-brand-950/80 mb-2">
                          Current Email
                        </p>
                        <div className="px-3 py-2 border border-brand-800/10 rounded-lg bg-brand-50/50 flex items-center gap-2">
                          <Mail className="h-4 w-4 text-brand-900/65" />
                          <span className="text-sm text-brand-900/70">
                            {user.email}
                          </span>
                        </div>
                      </div>

                      <div>
                        <label
                          htmlFor="new_email"
                          className="block text-sm font-medium text-brand-950/80 mb-2"
                        >
                          New Email Address
                        </label>
                        <Input
                          id="new_email"
                          type="email"
                          value={emailForm.new_email}
                          onChange={(e) =>
                            setEmailForm({
                              ...emailForm,
                              new_email: e.target.value,
                            })
                          }
                          placeholder="newemail@example.com"
                          className="border-brand-800/10 focus-visible:ring-brand-500/30 focus-visible:border-brand-500"
                          required
                        />
                      </div>

                      <div>
                        <label
                          htmlFor="confirm_email"
                          className="block text-sm font-medium text-brand-950/80 mb-2"
                        >
                          Confirm New Email
                        </label>
                        <Input
                          id="confirm_email"
                          type="email"
                          value={emailForm.confirm_email}
                          onChange={(e) =>
                            setEmailForm({
                              ...emailForm,
                              confirm_email: e.target.value,
                            })
                          }
                          placeholder="newemail@example.com"
                          className="border-brand-800/10 focus-visible:ring-brand-500/30 focus-visible:border-brand-500"
                          required
                        />
                      </div>

                      <div>
                        <label
                          htmlFor="email_password"
                          className="block text-sm font-medium text-brand-950/80 mb-2"
                        >
                          Current Password
                        </label>
                        <PasswordInput
                          id="email_password"
                          value={emailForm.password}
                          onChange={(e) =>
                            setEmailForm({
                              ...emailForm,
                              password: e.target.value,
                            })
                          }
                          placeholder="Enter current password"
                          className="border-brand-800/10 focus-visible:ring-brand-500/30 focus-visible:border-brand-500"
                          autoComplete="current-password"
                          required
                        />
                        <p className="text-xs text-brand-900/65 mt-2">
                          Enter your current password to confirm this change
                        </p>
                      </div>

                      <Button
                        type="submit"
                        disabled={isLoading}
                        className="w-full bg-brand-600 hover:bg-brand-500 text-white shadow-lg shadow-brand-900/15"
                      >
                        {isLoading ? (
                          <>
                            <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                            Saving...
                          </>
                        ) : (
                          'Change Email'
                        )}
                      </Button>
                    </form>
                  </CardContent>
                </Card>
              )}

              {/* Change Password */}
              {activeTab === 'password' && (
                <Card className="bg-white/95 border-brand-800/10 backdrop-blur">
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2 text-brand-950">
                      <Lock className="h-5 w-5 text-brand-700" />
                      Change Password
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <form onSubmit={handlePasswordUpdate} className="space-y-6">
                      <div>
                        <label
                          htmlFor="old_password"
                          className="block text-sm font-medium text-brand-950/80 mb-2"
                        >
                          Current Password
                        </label>
                        <PasswordInput
                          id="old_password"
                          value={passwordForm.old_password}
                          onChange={(e) =>
                            setPasswordForm({
                              ...passwordForm,
                              old_password: e.target.value,
                            })
                          }
                          placeholder="Enter current password"
                          className="border-brand-800/10 focus-visible:ring-brand-500/30 focus-visible:border-brand-500"
                          autoComplete="current-password"
                          required
                        />
                      </div>

                      <div>
                        <label
                          htmlFor="new_password"
                          className="block text-sm font-medium text-brand-950/80 mb-2"
                        >
                          New Password
                        </label>
                        <PasswordInput
                          id="new_password"
                          value={passwordForm.new_password}
                          onChange={(e) =>
                            setPasswordForm({
                              ...passwordForm,
                              new_password: e.target.value,
                            })
                          }
                          placeholder="Enter new password"
                          className="border-brand-800/10 focus-visible:ring-brand-500/30 focus-visible:border-brand-500"
                          autoComplete="new-password"
                          required
                        />
                        <p className="text-xs text-brand-900/65 mt-2">
                          Must be at least 8 characters
                        </p>
                      </div>

                      <div>
                        <label
                          htmlFor="confirm_password"
                          className="block text-sm font-medium text-brand-950/80 mb-2"
                        >
                          Confirm New Password
                        </label>
                        <PasswordInput
                          id="confirm_password"
                          value={passwordForm.confirm_password}
                          onChange={(e) =>
                            setPasswordForm({
                              ...passwordForm,
                              confirm_password: e.target.value,
                            })
                          }
                          placeholder="Re-enter new password"
                          className="border-brand-800/10 focus-visible:ring-brand-500/30 focus-visible:border-brand-500"
                          autoComplete="new-password"
                          required
                        />
                      </div>

                      <Button
                        type="submit"
                        disabled={isLoading}
                        className="w-full bg-brand-600 hover:bg-brand-500 text-white shadow-lg shadow-brand-900/15"
                      >
                        {isLoading ? (
                          <>
                            <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                            Updating...
                          </>
                        ) : (
                          'Change Password'
                        )}
                      </Button>
                    </form>
                  </CardContent>
                </Card>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function UserProfile() {
  return (
    <Protect>
      <UserProfileContent />
    </Protect>
  );
}

/**
 * Refused on the server, before this route renders a byte.
 *
 * `.server` so it never reaches the browser bundle. The in-page guard stays as
 * the answer for a client-side navigation; this is what stops a typed URL from
 * rendering the surface at all, rather than showing it and bouncing.
 */
export const middleware = [requireSession];
