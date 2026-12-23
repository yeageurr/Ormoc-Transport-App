import { isAxiosError } from 'axios';

import { authClient } from './authAPI';
import { readableServerMessage } from '@/utils/serverErrorMessages';

export type VehicleRegistrationStatus = 'pending' | 'verified' | 'rejected';

export interface VehicleRegistrationResponse {
  vehicle_id: number;
  verification_status: 'pending';
}

export interface VehicleRegistrationStatusResponse {
  vehicle_id: number;
  plate_number: string;
  body_number: string;
  body_color: string;
  vehicle_type: string;
  registry_expiration: string;
  verification_status: VehicleRegistrationStatus;
  rejection_reason: string | null;
  reviewed_at: string | null;
  has_document: boolean;
}

export interface VehicleRegistrationDocumentResponse {
  url: string;
  expires_in: number;
}

export interface VehicleRegistrationFields {
  plate_number: string;
  body_number: string;
  body_color: string;
  vehicle_type: string;
  registry_expiration: string;
  document?: { uri: string; name: string; type: string } | null;
}

export interface VehicleRegistrationChanges {
  plate_number?: string;
  body_number?: string;
  body_color?: string;
  vehicle_type?: string;
  registry_expiration?: string;
  document?: { uri: string; name: string; type: string } | null;
}

export const VEHICLE_UPLOAD_TIMEOUT_MS = 30_000;

function appendFile(form: FormData, document: NonNullable<VehicleRegistrationFields['document']>) {
  form.append('document', document as unknown as Blob);
}

function buildFormData(fields: VehicleRegistrationFields | VehicleRegistrationChanges): FormData {
  const form = new FormData();
  for (const key of ['plate_number', 'body_number', 'body_color', 'vehicle_type', 'registry_expiration'] as const) {
    const value = fields[key];
    if (value !== undefined) form.append(key, value);
  }
  if (fields.document) appendFile(form, fields.document);
  return form;
}

export async function getMyVehicleRegistration(): Promise<VehicleRegistrationStatusResponse> {
  const { data } = await authClient.get<VehicleRegistrationStatusResponse>('/vehicles/mine/registration');
  return data;
}

export async function getVehicleRegistrationDocument(
  vehicleId: number,
): Promise<VehicleRegistrationDocumentResponse> {
  const { data } = await authClient.get<VehicleRegistrationDocumentResponse>(
    `/vehicles/${vehicleId}/registration-document`,
  );
  return data;
}

export async function registerMyVehicle(fields: VehicleRegistrationFields): Promise<VehicleRegistrationResponse> {
  const { data } = await authClient.post<VehicleRegistrationResponse>(
    '/vehicles/mine',
    buildFormData(fields),
    { timeout: VEHICLE_UPLOAD_TIMEOUT_MS, headers: { 'Content-Type': 'multipart/form-data' } },
  );
  return data;
}

export async function resubmitMyVehicleRegistration(
  fields: VehicleRegistrationChanges,
): Promise<VehicleRegistrationResponse> {
  const { data } = await authClient.post<VehicleRegistrationResponse>(
    '/vehicles/mine/resubmit',
    buildFormData(fields),
    { timeout: VEHICLE_UPLOAD_TIMEOUT_MS, headers: { 'Content-Type': 'multipart/form-data' } },
  );
  return data;
}

export function getVehicleRegistrationErrorMessage(error: unknown, fallback = 'Something went wrong. Please try again.') {
  if (isAxiosError(error)) {
    const message = error.response?.data?.error?.message;
    if (typeof message === 'string' && message.trim()) return readableServerMessage(message);
    if (!error.response) return 'Could not connect. Check your connection and try again.';
  }
  return fallback;
}
