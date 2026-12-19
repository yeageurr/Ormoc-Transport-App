import { authClient } from './authAPI';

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
): Promise<DriverRegistrationResponse> {
  const { data } = await authClient.post<DriverRegistrationResponse>(
    '/auth/register-driver',
    payload,
  );
  return data;
}
