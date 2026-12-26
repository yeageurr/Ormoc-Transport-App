import axios, { isAxiosError } from 'axios';
import type { AxiosError } from 'axios';
import * as SecureStore from 'expo-secure-store';
import type { LicensePhoto } from '@/types/licensePhoto';

const LICENSE_PHOTO_UPLOAD_TIMEOUT_MS = 60_000;

export type ApplicationStatus = 'unknown' | 'pending' | 'rejected' | 'approved' | 'error';
export type KnownApplicationStatus = Exclude<ApplicationStatus, 'unknown' | 'error'>;

export interface ApplicationStatusResponse {
  application_status: KnownApplicationStatus;
  // Optional for compatibility with an older server response during rollout.
  has_selfie?: boolean;
  submitted_at: string | null;
  rejection_reason: string | null;
  followup_available_at: string | null;
  followup_cooldown_until: string | null;
  can_follow_up: boolean;
  server_time: string;
  first_name: string | null;
  last_name: string | null;
  contact_number: string | null;
  email: string | null;
  license_num: string | null;
  license_expiry: string | null;
  username: string | null;
}

type ApplicationStatusHandler = (status: 'pending' | 'rejected') => void;
let applicationStatusHandler: ApplicationStatusHandler | null = null;

// Configure this per environment. For USB development, adb reverse maps the
// device's 127.0.0.1:8000 to the backend running on the development machine.
const API_BASE_URL = (process.env.EXPO_PUBLIC_API_URL ?? 'http://127.0.0.1:8000').replace(/\/$/, '');

const TOKEN_KEY = 'art_fusion_driver_token';

export const authClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export function registerApplicationStatusHandler(handler: ApplicationStatusHandler): () => void {
  applicationStatusHandler = handler;
  return () => {
    if (applicationStatusHandler === handler) applicationStatusHandler = null;
  };
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: AuthenticatedUser;
  must_change_password: boolean;
}

export interface AuthenticatedUser {
  account_id: number;
  role: string;
  username: string;
  first_name: string | null;
  last_name: string | null;
  must_change_password: boolean;
}

/**
 * Logs a driver in against the backend and persists the JWT securely
 * on-device (SecureStore, not AsyncStorage — this is a credential).
 */
export async function loginDriver(
  username: string,
  password: string
): Promise<LoginResponse> {
  const response = await authClient.post<LoginResponse>('/auth/login', {
    username,
    password,
    portal: 'driver',
  });

  if (!response.data.access_token) {
    throw new Error('Login succeeded, but the server did not return an access token.');
  }

  await SecureStore.setItemAsync(TOKEN_KEY, response.data.access_token);

  return response.data;
}

function passwordResetDestination(contact: string): { email: string } | { phone: string } {
  const value = contact.trim();
  return value.includes('@') ? { email: value.toLowerCase() } : { phone: value };
}

export async function requestPasswordResetCode(contact: string): Promise<void> {
  await authClient.post('/auth/password-reset/request-code', passwordResetDestination(contact));
}

export async function resendPasswordResetCode(contact: string): Promise<void> {
  await authClient.post('/auth/password-reset/resend-code', passwordResetDestination(contact));
}

export async function verifyPasswordResetCode(contact: string, code: string): Promise<string> {
  const { data } = await authClient.post<{ reset_token: string }>('/auth/password-reset/verify-code', {
    ...passwordResetDestination(contact),
    code,
  });
  return data.reset_token;
}

export async function completePasswordReset(
  resetToken: string,
  newPassword: string,
  confirmPassword: string,
): Promise<void> {
  await authClient.post('/auth/password-reset/complete', {
    reset_token: resetToken,
    new_password: newPassword,
    confirm_password: confirmPassword,
  });
  // A password reset invalidates any previously saved mobile session. The
  // backend clears its cookie, but native requests authenticate via SecureStore.
  await SecureStore.deleteItemAsync(TOKEN_KEY);
}

/** Reads the stored JWT, if any (e.g. for an app-launch auth check). */
export async function getStoredToken(): Promise<string | null> {
  return SecureStore.getItemAsync(TOKEN_KEY);
}

/** Clears the stored JWT on logout. */
export async function logoutDriver(): Promise<void> {
  await SecureStore.deleteItemAsync(TOKEN_KEY);
}

/** Returns the current driver's profile details for an existing session. */
export async function getCurrentUser(): Promise<AuthenticatedUser> {
  const { data } = await authClient.get<AuthenticatedUser>('/auth/me?portal=driver');
  return data;
}

export async function getMyApplicationStatus(): Promise<ApplicationStatusResponse> {
  const { data } = await authClient.get<ApplicationStatusResponse>('/users/me/application');
  return data;
}

export interface DriverApplicationFollowupResponse {
  followup_cooldown_until: string | null;
}

export interface DriverApplicationResubmitRequest {
  first_name?: string;
  last_name?: string;
  contact_number?: string;
  email?: string | null;
  license_num?: string;
  license_expiry?: string;
  username?: string | null;
}

export interface DriverApplicationResubmitResponse {
  driver_id: string;
  application_status: 'pending';
}

export async function sendDriverApplicationFollowup(): Promise<DriverApplicationFollowupResponse> {
  const { data } = await authClient.post<DriverApplicationFollowupResponse>(
    '/users/me/application/followup',
  );
  return data;
}

export async function resubmitDriverApplication(
  payload: DriverApplicationResubmitRequest,
  photo?: LicensePhoto | null,
  selfie?: LicensePhoto | null,
): Promise<DriverApplicationResubmitResponse> {
  if (photo || selfie) {
    const form = new FormData();
    Object.entries(payload).forEach(([key, value]) => {
      if (value === undefined || (key === 'username' && value === null)) return;
      // The API treats an explicitly blank email as a request to clear it.
      form.append(key, key === 'email' && value === null ? '' : String(value));
    });
    if (photo) form.append('license_photo', photo as unknown as Blob);
    if (selfie) form.append('selfie', selfie as unknown as Blob);
    const { data } = await authClient.post<DriverApplicationResubmitResponse>(
      '/users/me/application/resubmit-with-license-photo',
      form,
      { timeout: LICENSE_PHOTO_UPLOAD_TIMEOUT_MS, headers: { 'Content-Type': 'multipart/form-data' } },
    );
    return data;
  }

  const { data } = await authClient.post<DriverApplicationResubmitResponse>(
    '/users/me/application/resubmit',
    payload,
  );
  return data;
}

export function isKnownApplicationStatus(value: unknown): value is KnownApplicationStatus {
  return value === 'pending' || value === 'rejected' || value === 'approved';
}

/**
 * Account status is checked by the backend on every authenticated request.
 * Only authentication failures and account deactivation should end a local
 * session; network errors must leave the driver signed in for retry.
 */
export function isSessionRevoked(error: unknown): boolean {
  if (!axios.isAxiosError(error)) {
    return false;
  }

  const response = error as AxiosError<{
    detail?: string;
    error?: { message?: string };
  }>;
  const status = response.response?.status;
  const detail = response.response?.data?.detail
    ?? response.response?.data?.error?.message
    ?? '';

  return status === 401 || (
    status === 403 &&
    (detail.includes('Account is disabled') || detail.includes('Account is suspended'))
  );
}

// Attaches the stored token to every outgoing request automatically,
// so screens/other API modules (gpsAPI, tripsAPI) don't need to pass it manually.
authClient.interceptors.request.use(async (config) => {
  const token = await getStoredToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

authClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (isAxiosError<{ error?: { details?: { application_code?: unknown } } }>(error)) {
      const responseUrl = error.config?.url?.split('?')[0] ?? '';
      const isApplicationStatusRequest = responseUrl.endsWith('/users/me/application');
      const applicationCode = error.response?.data?.error?.details?.application_code;
      if (error.response?.status === 403 && !isApplicationStatusRequest) {
        if (applicationCode === 'application_pending') applicationStatusHandler?.('pending');
        if (applicationCode === 'application_rejected') applicationStatusHandler?.('rejected');
      }
    }
    return Promise.reject(error);
  },
);
