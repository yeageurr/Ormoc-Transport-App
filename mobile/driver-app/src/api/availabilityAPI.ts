import { authClient } from './authAPI';

export type AvailabilityRequestAction = 'confirm' | 'decline';

export type AvailabilityRequestResponse = {
  request_id: number;
  status: 'confirmed' | 'declined';
  responded_at: string;
  expires_at: string;
};

export async function respondToAvailabilityRequest(
  requestId: number,
  action: AvailabilityRequestAction,
): Promise<AvailabilityRequestResponse> {
  const { data } = await authClient.post<AvailabilityRequestResponse>(
    `/driver-availability-requests/${requestId}/respond`,
    { action },
  );
  return data;
}
