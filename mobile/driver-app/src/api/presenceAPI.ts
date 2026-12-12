import { authClient } from './authAPI';

export type HeartbeatResponse = {
  active: boolean;
  pending_request: Record<string, unknown> | null;
};

export async function sendHeartbeat(): Promise<HeartbeatResponse> {
  const { data } = await authClient.post<HeartbeatResponse>('/driver-presence/heartbeat');
  return data;
}
