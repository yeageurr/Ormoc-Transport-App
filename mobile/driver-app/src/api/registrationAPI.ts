import { authClient } from './authAPI';
import type { LicensePhoto } from '@/types/licensePhoto';

export const LICENSE_PHOTO_UPLOAD_TIMEOUT_MS = 60_000;

export interface DriverRegistrationRequest {
  first_name: string;
  last_name: string;
  contact_number: string;
  username?: string;
  email?: string;
  license_num: string;
  license_expiry: string;
  password: string;
}

export interface DriverRegistrationResponse {
  driver_id: string;
  application_status: 'pending';
}

export async function registerDriver(
  payload: DriverRegistrationRequest,
  photo?: LicensePhoto | null,
  selfie?: LicensePhoto | null,
): Promise<DriverRegistrationResponse> {
  if (photo || selfie) {
    const form = new FormData();
    Object.entries(payload).forEach(([key, value]) => form.append(key, value));
    if (photo) form.append('license_photo', photo as unknown as Blob);
    if (selfie) form.append('selfie', selfie as unknown as Blob);
    const { data } = await authClient.post<DriverRegistrationResponse>(
      '/auth/register-driver-with-license-photo',
      form,
      { timeout: LICENSE_PHOTO_UPLOAD_TIMEOUT_MS, headers: { 'Content-Type': 'multipart/form-data' } },
    );
    return data;
  }

  const { data } = await authClient.post<DriverRegistrationResponse>(
    '/auth/register-driver',
    payload,
  );
  return data;
}
