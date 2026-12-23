const EXACT_SERVER_MESSAGE_TRANSLATIONS: Record<string, string> = {
  'plate_number is already registered.': 'Plate number is already registered.',
  'body_number is already registered.': 'Body number is already registered.',
  'body_color must be a valid hex color, e.g. #1D9E75': 'Body color must be a valid hex color, e.g. #1D9E75',
};

const SERVER_FIELD_LABELS: Record<string, string> = {
  plate_number: 'Plate number',
  body_number: 'Body number',
  body_color: 'Body color',
  vehicle_type: 'Vehicle type',
  registry_expiration: 'Registry expiry',
  document: 'OR/CR photo',
  current_password: 'Current password',
  new_password: 'New password',
  confirm_password: 'Confirm new password',
  code: 'Verification code',
  verification_token: 'Verification token',
  password: 'Password',
};

export function readableServerMessage(message: string): string {
  return EXACT_SERVER_MESSAGE_TRANSLATIONS[message] ?? message;
}

export function readableServerField(field: unknown): string | null {
  return typeof field === 'string' ? SERVER_FIELD_LABELS[field] ?? null : null;
}
