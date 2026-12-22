import { isAxiosError } from 'axios';

import { authClient } from './authAPI';

export interface VehicleBorrowRoute {
  origin_name: string;
  destination_name: string;
}

export interface VehiclePoolItem {
  vehicle_id: number;
  plate_number: string;
  body_number: string;
  body_color: string;
  vehicle_type: string;
  condition: string;
  pickup_location: string | null;
  owner_name: string;
  last_trip_route: VehicleBorrowRoute | null;
}

export interface VehiclePoolResponse {
  items: VehiclePoolItem[];
  total: number;
  page: number;
  limit: number;
}

export interface BorrowRequestCreated {
  request_id: number;
  vehicle_id: number;
  status: string;
  created_at: string;
}

export interface BorrowRequestCancelled {
  request_id: number;
  status: string;
  decided_at: string;
}

export interface BorrowRequestReturnResponse {
  request_id: number;
  status: 'approved';
  return_requested_at: string;
}

export interface BorrowRequestVehicle {
  vehicle_id: number;
  plate_number: string;
  body_color: string;
  vehicle_type: string;
  pickup_location: string | null;
}

export interface BorrowRequestOwner {
  name: string;
  contact_number: string;
}

export interface BorrowRequestMineItem {
  request_id: number;
  status: string;
  created_at: string;
  decided_at: string | null;
  owner_message: string | null;
  return_requested_at: string | null;
  ended_at: string | null;
  return_note: string | null;
  vehicle: BorrowRequestVehicle;
  owner: BorrowRequestOwner | null;
}

export interface BorrowRequestMineResponse {
  items: BorrowRequestMineItem[];
  total: number;
  page: number;
  limit: number;
}

export async function getVehiclePool(page: number, limit: number): Promise<VehiclePoolResponse> {
  const { data } = await authClient.get<VehiclePoolResponse>('/borrowing/pool', {
    params: { page, limit },
  });
  return data;
}

export async function createBorrowRequest(vehicleId: number): Promise<BorrowRequestCreated> {
  const { data } = await authClient.post<BorrowRequestCreated>('/borrowing/requests', {
    vehicle_id: vehicleId,
  });
  return data;
}

export async function cancelBorrowRequest(requestId: number): Promise<BorrowRequestCancelled> {
  const { data } = await authClient.post<BorrowRequestCancelled>(
    `/borrowing/requests/${requestId}/cancel`,
  );
  return data;
}

export async function requestBorrowReturn(requestId: number): Promise<BorrowRequestReturnResponse> {
  const { data } = await authClient.post<BorrowRequestReturnResponse>(
    `/borrowing/requests/${requestId}/return`,
  );
  return data;
}

export async function getMyBorrowRequests(page: number, limit: number): Promise<BorrowRequestMineResponse> {
  const { data } = await authClient.get<BorrowRequestMineResponse>('/borrowing/requests/mine', {
    params: { page, limit },
  });
  return data;
}

export function getBorrowingErrorMessage(error: unknown, fallback = 'Could not reach the server. Check your connection and try again.'): string {
  if (!isAxiosError<{ error?: { message?: unknown } }>(error)) return fallback;
  const message = error.response?.data?.error?.message;
  return typeof message === 'string' && message.trim() ? message : fallback;
}
