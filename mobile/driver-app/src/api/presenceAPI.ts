import { authClient } from './authAPI';

export type PendingAvailabilityRequest = {
  request_id: number;
  route_id: number;
  expires_at: string;
};

export type HeartbeatResponse = {
  active: boolean;
  pending_request: PendingAvailabilityRequest | null;
};

export async function sendHeartbeat(): Promise<HeartbeatResponse> {
  const { data } = await authClient.post<HeartbeatResponse>('/driver-presence/heartbeat');
  return data;
}
