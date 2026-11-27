/**
 * The browser's HTTP clients.
 *
 * Both talk to our own server, never to Django directly. `/bff/*` reads the
 * httpOnly session cookie, attaches `Authorization: Bearer` on the way out and
 * refreshes the token when it is close to expiring — so nothing here holds a
 * token, and there is no client-side refresh to race.
 *
 * That removes three things this file used to carry: a request interceptor
 * that read the token out of redux, a refresh-and-retry dance on 401 with its
 * own in-flight promise, and the excluded-paths list that kept the dance from
 * recursing. The server does all of it, once, where the cookie is.
 */

import axios from 'axios';
import type { AxiosError, InternalAxiosRequestConfig } from 'axios';
import { store } from '~/store';
import { clearAuth } from '~/store/slices/auth-slice';
import { openModal } from '~/store/slices/modal-slice';
import { getAnonId } from '~/lib/api/anon-id';

/** Django's `/api/...`, proxied. */
export const apiClient = axios.create({
  baseURL: '/bff/api',
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' },
  withCredentials: true,
});

/**
 * Django's `/auth/...`, which sits beside `/api` rather than under it.
 *
 * The base stops at `/bff` because every call site already writes the
 * `/auth/` prefix — putting it here too produced `/bff/auth/auth/profile/`.
 */
export const authClient = axios.create({
  baseURL: '/bff',
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' },
  withCredentials: true,
});

const requestInterceptor = (config: InternalAxiosRequestConfig) => {
  // Identify anonymous visitors for the free-usage quota. Harmless for
  // signed-in users (the backend ignores it once authenticated).
  const anonId = getAnonId();
  if (anonId) {
    config.headers['X-Anon-Id'] = anonId;
  }
  return config;
};

const requestErrorInterceptor = (error: AxiosError) => Promise.reject(error);

// Anonymous free-usage limit reached — the API returns a structured body so we
// can prompt the visitor to create an account. Returns true when handled.
const handleForbidden = (error: AxiosError): boolean => {
  const data = error.response?.data as
    | { reason?: string; feature?: string; limit?: number }
    | undefined;
  if (data?.reason === 'free_limit_reached') {
    store.dispatch(
      openModal({
        key: 'authWall',
        data: { feature: data.feature, limit: data.limit },
      })
    );
    return true;
  }
  console.error(
    'Forbidden: You do not have permission to access this resource'
  );
  return false;
};

const responseErrorInterceptor = async (error: AxiosError) => {
  if (error.response) {
    switch (error.response.status) {
      case 401:
        // The server already tried to refresh before proxying this call, so a
        // 401 here means the session is genuinely over — retrying would just
        // ask the same dead token twice.
        store.dispatch(clearAuth());
        break;
      case 403:
        handleForbidden(error);
        break;
      case 404:
        console.error('Resource not found');
        break;
      case 500:
        console.error('Server error: Please try again later');
        break;
      default:
        console.error('API Error:', error.response.data);
    }
  } else if (error.request) {
    console.error('Network error: Please check your internet connection');
  } else {
    console.error('Request error:', error.message);
  }

  return Promise.reject(error);
};

[apiClient, authClient].forEach((client) => {
  client.interceptors.request.use(requestInterceptor, requestErrorInterceptor);
  client.interceptors.response.use(
    (response) => response,
    responseErrorInterceptor
  );
});

export default apiClient;
