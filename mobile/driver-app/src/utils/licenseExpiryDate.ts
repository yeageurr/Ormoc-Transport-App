export function localNoonFromDateString(value: string): Date {
  const [year, month, day] = value.split('-').map(Number);
  return new Date(year, month - 1, day, 12, 0, 0, 0);
}

export function dateStringFromLocalDate(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

export function safeLicenseExpiryPickerDate(value: string, manilaToday: string): Date {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  const validCalendarDate = match !== null && (() => {
    const [, year, month, day] = match;
    const date = new Date(Date.UTC(Number(year), Number(month) - 1, Number(day)));
    return date.toISOString().slice(0, 10) === value;
  })();
  const validFutureDate = validCalendarDate && value >= manilaToday;
  return localNoonFromDateString(validFutureDate ? value : manilaToday);
}
