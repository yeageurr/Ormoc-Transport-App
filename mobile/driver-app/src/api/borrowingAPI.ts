import { isAxiosError } from 'axios';

import { authClient } from './authAPI';

export interface VehicleBorrowRoute {
  origin_name: string;
  destination_name: string;
}

export type VehicleVerificationStatus = 'pending' | 'verified' | 'rejected';

export interface OwnedVehicleLentOut {
  request_id: number | null;
  borrower_name: string;
  lent_since: string | null;
  return_requested_at: string | null;
}

export interface OwnedVehicleItem {
  vehicle_id: number;
  plate_number: string;
  body_number: string;
  vehicle_type: string;
  body_color: string;
  condition: string;
  verification_status: VehicleVerificationStatus;
  is_listed_for_borrow: boolean;
  pickup_location: string | null;
  last_trip_route: VehicleBorrowRoute | null;
  lent_out: OwnedVehicleLentOut | null;
}

export interface OwnedVehicleResponse {
  vehicle: OwnedVehicleItem | null;
}

export interface VehicleListingResponse {
  vehicle_id: number;
  is_listed_for_borrow: boolean;
  pickup_location: string | null;
  cancelled_request_count: number;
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

export interface BorrowRequestBorrower {
  first_name: string;
  last_name: string;
  contact_number: string;
  license_number_masked: string;
  license_expiry_date: string;
}

export interface IncomingBorrowRequestItem {
  request_id: number;
  vehicle_id: number;
  status: string;
  created_at: string;
  decided_at: string | null;
  owner_message: string | null;
  return_requested_at: string | null;
  ended_at: string | null;
  return_note: string | null;
  borrower: BorrowRequestBorrower | null;
}

export interface IncomingBorrowRequestResponse {
  items: IncomingBorrowRequestItem[];
  total: number;
  page: number;
  limit: number;
}

export interface BorrowRequestDecisionResponse {
  request_id: number;
  status: 'approved' | 'rejected';
  decided_at: string;
}

export interface BorrowRequestConfirmReturnResponse {
  request_id: number;
  status: 'ended';
  ended_at: string;
  return_note: string | null;
}

export async function getVehiclePool(page: number, limit: number): Promise<VehiclePoolResponse> {
  const { data } = await authClient.get<VehiclePoolResponse>('/borrowing/pool', {
    params: { page, limit },
  });
  return data;
}

export async function getMyOwnedVehicle(): Promise<OwnedVehicleResponse> {
  const { data } = await authClient.get<OwnedVehicleResponse>('/borrowing/vehicles/mine');
  return data;
}

export async function listMyVehicleForBorrowing(
  pickupLocation: string,
): Promise<VehicleListingResponse> {
  const { data } = await authClient.put<VehicleListingResponse>(
    '/borrowing/vehicles/mine/listing',
    { pickup_location: pickupLocation },
  );
  return data;
}

export async function unlistMyVehicleFromBorrowing(): Promise<VehicleListingResponse> {
  const { data } = await authClient.delete<VehicleListingResponse>(
    '/borrowing/vehicles/mine/listing',
  );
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

export async function getIncomingBorrowRequests(
  page: number,
  limit: number,
): Promise<IncomingBorrowRequestResponse> {
  const { data } = await authClient.get<IncomingBorrowRequestResponse>('/borrowing/requests/incoming', {
    params: { status: 'pending', page, limit },
  });
  return data;
}

export async function approveBorrowRequest(
  requestId: number,
): Promise<BorrowRequestDecisionResponse> {
  const { data } = await authClient.post<BorrowRequestDecisionResponse>(
    `/borrowing/requests/${requestId}/approve`,
  );
  return data;
}

export async function rejectBorrowRequest(
  requestId: number,
  ownerMessage: string,
): Promise<BorrowRequestDecisionResponse> {
  const { data } = await authClient.post<BorrowRequestDecisionResponse>(
    `/borrowing/requests/${requestId}/reject`,
    { owner_message: ownerMessage },
  );
  return data;
}

export async function confirmBorrowReturn(
  requestId: number,
  note?: string,
): Promise<BorrowRequestConfirmReturnResponse> {
  const { data } = await authClient.post<BorrowRequestConfirmReturnResponse>(
    `/borrowing/requests/${requestId}/confirm-return`,
    note ? { note } : undefined,
  );
  return data;
}

export function getBorrowingErrorMessage(error: unknown, fallback = 'Could not reach the server. Check your connection and try again.'): string {
  if (!isAxiosError<{ error?: { message?: unknown } }>(error)) return fallback;
  const message = error.response?.data?.error?.message;
  return typeof message === 'string' && message.trim() ? message : fallback;
}
