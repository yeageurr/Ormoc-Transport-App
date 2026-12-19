export type DriverFieldName =
  | 'first_name'
  | 'last_name'
  | 'contact_number'
  | 'username'
  | 'email'
  | 'license_num'
  | 'license_expiry'
  | 'password'
  | 'confirm_password';

export type DriverFieldErrors = Partial<Record<DriverFieldName, string>>;

export interface DriverProfileFields {
  first_name: string;
  last_name: string;
  contact_number: string;
  username: string;
  email: string;
  license_num: string;
  license_expiry: string;
}

export const PASSWORD_RULE = /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,}$/;
export const USERNAME_RULE = /^[A-Za-z0-9_.]{3,30}$/;

export function getPhilippineToday(): string {
  return new Date(Date.now() + 8 * 60 * 60 * 1000).toISOString().slice(0, 10);
}

export function isRealDate(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const parsed = new Date(`${value}T00:00:00.000Z`);
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value;
}

export function utf8ByteLength(value: string): number {
  return Array.from(value).reduce((total, character) => {
    const codePoint = character.codePointAt(0) ?? 0;
    if (codePoint <= 0x7f) return total + 1;
    if (codePoint <= 0x7ff) return total + 2;
    if (codePoint <= 0xffff) return total + 3;
    return total + 4;
  }, 0);
}

export function validateDriverProfileFields(values: DriverProfileFields): DriverFieldErrors {
  const errors: DriverFieldErrors = {};
  const first = values.first_name.trim();
  const last = values.last_name.trim();
  const phone = values.contact_number.trim();
  const username = values.username.trim();
  const email = values.email.trim();
  const license = values.license_num.trim();
  const expiry = values.license_expiry.trim();

  if (!first) errors.first_name = 'Enter your first name.';
  if (!last) errors.last_name = 'Enter your last name.';
  if (!/^\d{11}$/.test(phone)) errors.contact_number = 'Enter exactly 11 digits.';
  if (username && !USERNAME_RULE.test(username)) {
    errors.username = 'Use 3 to 30 letters, numbers, underscores or periods.';
  } else if (/^\d+$/.test(username) && username !== phone) {
    errors.username = 'A numeric username must match your phone number.';
  }
  if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    errors.email = 'Enter a valid email address.';
  }
  if (license.length < 1 || license.length > 13) {
    errors.license_num = 'Enter a license number from 1 to 13 characters.';
  }
  if (!isRealDate(expiry)) {
    errors.license_expiry = 'Enter a real date in YYYY-MM-DD format.';
  } else if (expiry < getPhilippineToday()) {
    errors.license_expiry = 'License expiry cannot be before today in the Philippines.';
  }

  return errors;
}

export function validateDriverRegistrationFields(
  values: DriverProfileFields,
  password: string,
  confirmPassword: string,
): DriverFieldErrors {
  const errors = validateDriverProfileFields(values);
  if (!PASSWORD_RULE.test(password)) {
    errors.password = 'Use at least 8 characters with uppercase, lowercase and a number.';
  } else if (utf8ByteLength(password) > 72) {
    errors.password = 'Password must be no more than 72 UTF-8 bytes.';
  }
  if (password !== confirmPassword) errors.confirm_password = 'Passwords do not match.';
  return errors;
}

export function driverFieldFromUnknown(value: unknown): DriverFieldName | null {
  const fields: DriverFieldName[] = [
    'first_name', 'last_name', 'contact_number', 'username', 'email',
    'license_num', 'license_expiry', 'password', 'confirm_password',
  ];
  return typeof value === 'string' && fields.includes(value as DriverFieldName)
    ? value as DriverFieldName
    : null;
}

export function duplicateFieldFromMessage(message: string): DriverFieldName | null {
  const fields: Record<string, DriverFieldName> = {
    'contact_number is already registered.': 'contact_number',
    'license_num is already registered.': 'license_num',
    'email is already registered.': 'email',
    'username is already registered.': 'username',
  };
  return fields[message] ?? null;
}

export function friendlyDuplicate(
  message: string,
  usernameDefaultsToPhone = false,
): { field: DriverFieldName; message: string } | null {
  const field = duplicateFieldFromMessage(message);
  if (!field) return null;
  if (field === 'contact_number') {
    return { field, message: 'This phone number is already registered.' };
  }
  if (field === 'username' && usernameDefaultsToPhone) {
    return { field: 'contact_number', message: 'This phone number is already used as a username.' };
  }
  if (field === 'username') return { field, message: 'This username is already registered.' };
  if (field === 'license_num') return { field, message: 'This license number is already registered.' };
  return { field, message: 'This email is already registered.' };
}
