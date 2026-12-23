import { Image } from 'expo-image';
import * as ImageManipulator from 'expo-image-manipulator';
import * as ImagePicker from 'expo-image-picker';
import DateTimePicker, { DateTimePickerAndroid } from '@react-native-community/datetimepicker';
import { isAxiosError } from 'axios';
import ColorPicker, { HueSlider, Panel1 } from 'reanimated-color-picker';
import { useRef, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  Modal,
  Pressable,
  Platform,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import {
  getVehicleRegistrationDocument,
  getVehicleRegistrationErrorMessage,
  registerMyVehicle,
  resubmitMyVehicleRegistration,
  type VehicleRegistrationChanges,
  type VehicleRegistrationStatusResponse,
} from '@/api/vehicleRegistrationAPI';
import { readableServerField, readableServerMessage } from '@/utils/serverErrorMessages';

const MAX_DOCUMENT_BYTES = 5 * 1024 * 1024;

export interface RegistrationValues {
  plate_number: string;
  body_number: string;
  body_color: string;
  vehicle_type: string;
  registry_expiration: string;
}

export interface RegistrationPhoto {
  uri: string;
  name: string;
  type: string;
}

interface VehicleRegistrationFormProps {
  rejectedVehicle?: VehicleRegistrationStatusResponse;
  values: RegistrationValues;
  initialValues: RegistrationValues;
  photo: RegistrationPhoto | null;
  onValuesChange: (values: RegistrationValues) => void;
  onPhotoChange: (photo: RegistrationPhoto | null) => void;
  onCancel: () => void;
  onSuccess: () => void;
  onCheckStatus: () => Promise<VehicleRegistrationStatusResponse | null>;
}

function manilaDate(value: string): string {
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return value;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return new Date(date.getTime() + 8 * 60 * 60 * 1000).toISOString().slice(0, 10);
}

function manilaToday(): string {
  return new Date(Date.now() + 8 * 60 * 60 * 1000).toISOString().slice(0, 10);
}

function localNoonFromDateString(value: string): Date {
  const [year, month, day] = value.split('-').map(Number);
  return new Date(year, month - 1, day, 12, 0, 0, 0);
}

function dateStringFromLocalDate(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function safePickerDate(value: string): Date {
  const today = manilaToday();
  const validValue = isCalendarDate(value) && value >= today ? value : today;
  return localNoonFromDateString(validValue);
}

function pickerRgbHex(value: string): string {
  const match = /^#?([0-9A-F]{6})(?:[0-9A-F]{2})?$/i.exec(value);
  return match ? `#${match[1].toUpperCase()}` : '#000000';
}

export function getVehicleRegistrationFormValues(vehicle: VehicleRegistrationStatusResponse): RegistrationValues {
  return {
    plate_number: vehicle.plate_number,
    body_number: vehicle.body_number,
    body_color: vehicle.body_color,
    vehicle_type: vehicle.vehicle_type,
    registry_expiration: manilaDate(vehicle.registry_expiration),
  };
}

function isCalendarDate(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const [year, month, day] = value.split('-').map(Number);
  const parsed = new Date(Date.UTC(year, month - 1, day));
  return parsed.getUTCFullYear() === year && parsed.getUTCMonth() === month - 1 && parsed.getUTCDate() === day;
}

function toManilaMidnight(value: string): string {
  return `${value}T00:00:00+08:00`;
}

function isNetworkFailure(error: unknown): boolean {
  return isAxiosError(error) && !error.response;
}

export default function VehicleRegistrationForm({
  rejectedVehicle,
  values,
  initialValues,
  photo,
  onValuesChange,
  onPhotoChange,
  onCancel,
  onSuccess,
  onCheckStatus,
}: VehicleRegistrationFormProps) {
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [requestError, setRequestError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [needsStatusCheck, setNeedsStatusCheck] = useState(false);
  const [checkingStatus, setCheckingStatus] = useState(false);
  const [datePickerVisible, setDatePickerVisible] = useState(false);
  const [dateDraft, setDateDraft] = useState<Date>(() => safePickerDate(values.registry_expiration));
  const [colorPickerVisible, setColorPickerVisible] = useState(false);
  const [colorDraft, setColorDraft] = useState(values.body_color.toUpperCase());
  const [colorPickerSession, setColorPickerSession] = useState(0);
  const [reviewing, setReviewing] = useState(false);
  const [reviewDocumentUrl, setReviewDocumentUrl] = useState<string | null>(null);
  const [reviewDocumentLoading, setReviewDocumentLoading] = useState(false);
  const [reviewDocumentError, setReviewDocumentError] = useState(false);
  const reviewDocumentRequest = useRef(0);
  const submitGuard = useRef(false);

  const setField = (key: keyof RegistrationValues, value: string) => {
    onValuesChange({ ...values, [key]: value });
    setFieldError(null);
  };

  const openExpiryPicker = () => {
    const today = manilaToday();
    const value = safePickerDate(values.registry_expiration);
    const minimumDate = localNoonFromDateString(today);
    if (Platform.OS === 'android') {
      DateTimePickerAndroid.open({
        value,
        minimumDate,
        mode: 'date',
        onChange: (event, selectedDate) => {
          if (event.type !== 'set' || !selectedDate) return;
          const selected = dateStringFromLocalDate(selectedDate);
          if (selected >= manilaToday()) setField('registry_expiration', selected);
        },
      });
      return;
    }
    setDateDraft(value);
    setDatePickerVisible(true);
  };

  const confirmExpiryDate = () => {
    const selected = dateStringFromLocalDate(dateDraft);
    if (selected >= manilaToday()) setField('registry_expiration', selected);
    setDatePickerVisible(false);
  };

  const openColorPicker = () => {
    setColorDraft(values.body_color.toUpperCase());
    setColorPickerSession((current) => current + 1);
    setColorPickerVisible(true);
  };

  const confirmColor = () => {
    const selected = pickerRgbHex(colorDraft);
    if (/^#[0-9A-F]{6}$/.test(selected) && selected.toUpperCase() !== values.body_color.toUpperCase()) {
      setField('body_color', selected);
    }
    setColorPickerVisible(false);
  };

  const handleReview = () => {
    if (busy || needsStatusCheck) return;
    const validationMessage = validate();
    if (validationMessage) {
      setFieldError(validationMessage);
      return;
    }

    setFieldError(null);
    setRequestError(null);
    setReviewing(true);
    setReviewDocumentUrl(null);
    setReviewDocumentError(false);
    if (rejectedVehicle && !photo && rejectedVehicle.has_document) {
      const requestId = ++reviewDocumentRequest.current;
      setReviewDocumentLoading(true);
      void getVehicleRegistrationDocument(rejectedVehicle.vehicle_id)
        .then((result) => {
          if (requestId === reviewDocumentRequest.current) setReviewDocumentUrl(result.url);
        })
        .catch(() => {
          if (requestId === reviewDocumentRequest.current) setReviewDocumentError(true);
        })
        .finally(() => {
          if (requestId === reviewDocumentRequest.current) setReviewDocumentLoading(false);
        });
    }
  };

  const backToEdit = () => {
    reviewDocumentRequest.current += 1;
    setReviewDocumentLoading(false);
    setReviewing(false);
  };

  const changed = {
    plate_number: values.plate_number.trim().toUpperCase() !== initialValues.plate_number.trim().toUpperCase(),
    body_number: values.body_number.trim().toUpperCase() !== initialValues.body_number.trim().toUpperCase(),
    body_color: values.body_color.trim().toUpperCase() !== initialValues.body_color.trim().toUpperCase(),
    vehicle_type: values.vehicle_type.trim() !== initialValues.vehicle_type.trim(),
    registry_expiration: values.registry_expiration !== initialValues.registry_expiration,
  };

  const pickDocument = async (fromCamera: boolean) => {
    try {
      if (fromCamera) {
        const permission = await ImagePicker.requestCameraPermissionsAsync();
        if (!permission.granted) {
          Alert.alert(
            'Camera permission needed',
            permission.canAskAgain
              ? 'Allow camera access to take a photo of your vehicle registration document.'
              : 'Camera access is disabled. Enable camera permission for this app in Settings, then try again.',
          );
          return;
        }
      }
      const result = fromCamera
        ? await ImagePicker.launchCameraAsync({
          mediaTypes: ['images'],
          quality: 1,
          preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Compatible,
        })
        : await ImagePicker.launchImageLibraryAsync({
          mediaTypes: ['images'],
          quality: 1,
          preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Compatible,
        });
      if (result.canceled || !result.assets[0]) return;
      const asset = result.assets[0];
      const targetWidth = Math.min(asset.width || 2000, 2000);
      const converted = await ImageManipulator.manipulateAsync(
        asset.uri,
        [{ resize: { width: targetWidth } }],
        { compress: 0.76, format: ImageManipulator.SaveFormat.JPEG, base64: true },
      );
      const base64 = converted.base64;
      if (!base64) {
        setRequestError('Could not verify the processed photo size. Choose the image again and retry.');
        return;
      }
      const padding = base64.endsWith('==') ? 2 : base64.endsWith('=') ? 1 : 0;
      const processedBytes = Math.floor((base64.length * 3) / 4) - padding;
      if (processedBytes > MAX_DOCUMENT_BYTES) {
        setRequestError('Photo is too large. Choose or take an image that is 5 MiB or smaller.');
        return;
      }
      onPhotoChange({ uri: converted.uri, name: 'vehicle-registration.jpg', type: 'image/jpeg' });
      setRequestError(null);
    } catch {
      setRequestError('Could not prepare that photo. Choose a JPEG or PNG image and try again.');
    }
  };

  const openPhotoChoices = () => {
    Alert.alert('Vehicle registration photo', 'Choose how to add the OR/CR photo.', [
      { text: 'Take photo', onPress: () => { void pickDocument(true); } },
      { text: 'Choose from photos', onPress: () => { void pickDocument(false); } },
      { text: 'Cancel', style: 'cancel' },
    ]);
  };

  const validate = (): string | null => {
    if (!values.plate_number.trim() || values.plate_number.trim().length > 8) return 'Plate number must be 1 to 8 characters.';
    if (!values.body_number.trim() || values.body_number.trim().length > 10) return 'Body number must be 1 to 10 characters.';
    if (!/^#[0-9A-Fa-f]{6}$/.test(values.body_color.trim())) return 'Choose a valid body color.';
    if (!values.vehicle_type.trim() || values.vehicle_type.trim().length > 50) return 'Vehicle type must be 1 to 50 characters.';
    if (!isCalendarDate(values.registry_expiration)) return 'Enter a valid expiry date as YYYY-MM-DD.';
    if (values.registry_expiration < manilaToday()) return 'Registration expiry cannot be before today in the Philippines.';
    if (!rejectedVehicle && !photo) return 'Add a clear JPEG or PNG photo of the OR/CR.';
    return null;
  };

  const recheckStatus = async () => {
    setCheckingStatus(true);
    try {
      const current = await onCheckStatus();
      setNeedsStatusCheck(false);
      if (current && current.verification_status !== 'rejected') onSuccess();
      return true;
    } catch {
      setNeedsStatusCheck(true);
      setRequestError('We could not confirm whether the registration was saved. Retry vehicle status before submitting again.');
      return false;
    } finally {
      setCheckingStatus(false);
    }
  };

  const handleSubmit = async () => {
    if (submitGuard.current || needsStatusCheck) return;
    const validationMessage = validate();
    if (validationMessage) {
      setFieldError(validationMessage);
      return;
    }
    submitGuard.current = true;
    setBusy(true);
    setFieldError(null);
    setRequestError(null);
    try {
      const normalized: RegistrationValues = {
        plate_number: values.plate_number.trim().toUpperCase(),
        body_number: values.body_number.trim().toUpperCase(),
        body_color: values.body_color.trim().toUpperCase(),
        vehicle_type: values.vehicle_type.trim(),
        registry_expiration: toManilaMidnight(values.registry_expiration),
      };
      if (rejectedVehicle) {
        const changed: VehicleRegistrationChanges = {};
        if (normalized.plate_number !== initialValues.plate_number.trim().toUpperCase()) changed.plate_number = normalized.plate_number;
        if (normalized.body_number !== initialValues.body_number.trim().toUpperCase()) changed.body_number = normalized.body_number;
        if (normalized.body_color !== initialValues.body_color.trim().toUpperCase()) changed.body_color = normalized.body_color;
        if (normalized.vehicle_type !== initialValues.vehicle_type.trim()) changed.vehicle_type = normalized.vehicle_type;
        if (values.registry_expiration !== initialValues.registry_expiration) changed.registry_expiration = normalized.registry_expiration;
        if (photo) changed.document = photo;
        await resubmitMyVehicleRegistration(changed);
      } else {
        await registerMyVehicle({ ...normalized, document: photo });
      }
      onSuccess();
      Alert.alert('Vehicle registration submitted', 'Your vehicle registration is pending review.');
    } catch (error) {
      const status = isAxiosError(error) ? error.response?.status : undefined;
      if (status === 413) {
        setRequestError('Photo is too large. Choose or take an image that is 5 MiB or smaller.');
      } else if (status === 409) {
        const message = getVehicleRegistrationErrorMessage(error);
        setRequestError(message);
        Alert.alert('Vehicle registration', message);
        void onCheckStatus().then((current) => {
          if (current && (!rejectedVehicle || current.verification_status !== 'rejected')) onSuccess();
        }).catch(() => undefined);
      } else if (status === 503) {
        setRequestError('Document storage is unavailable right now. Please try again later.');
      } else if (status === 422) {
        const details = isAxiosError(error) ? error.response?.data?.error?.details : null;
        const validationMessages = Array.isArray(details)
          ? details.flatMap((detail: { field?: unknown; message?: unknown }) => {
            if (typeof detail.message !== 'string' || !detail.message.trim()) return [];
            const message = readableServerMessage(detail.message);
            const fieldLabel = readableServerField(detail.field);
            return [fieldLabel && !message.toLowerCase().startsWith(fieldLabel.toLowerCase())
              ? `${fieldLabel}: ${message}`
              : message];
          })
          : [];
        setRequestError(validationMessages.join('\n') || 'Please check the vehicle details and photo, then try again.');
      } else {
        setRequestError(getVehicleRegistrationErrorMessage(error, 'Could not submit the registration. Check your connection and try again.'));
        if (isNetworkFailure(error)) {
          setNeedsStatusCheck(true);
          await recheckStatus();
        }
      }
    } finally {
      submitGuard.current = false;
      setBusy(false);
    }
  };

  return (
    <View style={styles.form}>
      <Text style={styles.heading}>
        {reviewing
          ? rejectedVehicle ? 'Review vehicle resubmission' : 'Review vehicle registration'
          : rejectedVehicle ? 'Resubmit vehicle registration' : 'Register a vehicle'}
      </Text>
      {!reviewing && rejectedVehicle?.rejection_reason ? <Text style={styles.reason}>Reason: {rejectedVehicle.rejection_reason}</Text> : null}
      {reviewing ? (
        <>
          <ReviewDetail label="Plate number" value={values.plate_number.trim().toUpperCase()} changed={Boolean(rejectedVehicle && changed.plate_number)} />
          <ReviewDetail label="Body number" value={values.body_number.trim().toUpperCase()} changed={Boolean(rejectedVehicle && changed.body_number)} />
          <ReviewDetail label="Vehicle type" value={values.vehicle_type.trim()} changed={Boolean(rejectedVehicle && changed.vehicle_type)} />
          <View style={styles.reviewRow}>
            <Text style={styles.reviewLabel}>Body color</Text>
            <View style={styles.reviewValueRow}>
              <View style={[styles.reviewColorSwatch, { backgroundColor: values.body_color.toUpperCase() }]} />
              <Text style={styles.reviewValue}>{values.body_color.toUpperCase()}</Text>
              {rejectedVehicle && changed.body_color ? <Text style={styles.changedBadge}>Changed</Text> : null}
            </View>
          </View>
          <ReviewDetail label="Registry expiry" value={values.registry_expiration} changed={Boolean(rejectedVehicle && changed.registry_expiration)} />
          <View style={styles.reviewPhotoBlock}>
            <Text style={styles.reviewLabel}>OR/CR photo</Text>
            {photo ? (
              <>
                <Image source={{ uri: photo.uri }} style={styles.reviewPhoto} contentFit="contain" />
                {rejectedVehicle ? <Text style={styles.changedBadge}>Replacement photo</Text> : null}
              </>
            ) : reviewDocumentLoading ? (
              <ActivityIndicator color="#2DD4BF" />
            ) : reviewDocumentUrl ? (
              <Image source={{ uri: reviewDocumentUrl }} style={styles.reviewPhoto} contentFit="contain" />
            ) : reviewDocumentError ? (
              <Text style={styles.reviewMuted}>Could not load the saved OR/CR photo.</Text>
            ) : rejectedVehicle?.has_document ? (
              <Text style={styles.reviewMuted}>Saved OR/CR photo unavailable.</Text>
            ) : (
              <Text style={styles.reviewMuted}>No saved OR/CR photo.</Text>
            )}
          </View>
          {fieldError ? <Text accessibilityRole="alert" style={styles.error}>{fieldError}</Text> : null}
          {requestError ? <Text accessibilityRole="alert" style={styles.error}>{requestError}</Text> : null}
          {needsStatusCheck ? (
            <Pressable accessibilityRole="button" disabled={checkingStatus} onPress={() => { void recheckStatus(); }} style={styles.secondaryButton}>
              {checkingStatus ? <ActivityIndicator color="#FFFFFF" /> : <Text style={styles.buttonText}>Retry vehicle status</Text>}
            </Pressable>
          ) : null}
          <View style={styles.reviewActions}>
            <Pressable accessibilityRole="button" disabled={busy} onPress={backToEdit} style={styles.secondaryButton}>
              <Text style={styles.buttonText}>Back</Text>
            </Pressable>
            <Pressable accessibilityRole="button" disabled={busy || needsStatusCheck} onPress={() => { void handleSubmit(); }} style={[styles.button, (busy || needsStatusCheck) && styles.disabled]}>
              {busy ? <ActivityIndicator color="#FFFFFF" /> : <Text style={styles.buttonText}>{rejectedVehicle ? 'Submit resubmission' : 'Submit'}</Text>}
            </Pressable>
          </View>
        </>
      ) : (
        <>
      <Field label="Plate number" value={values.plate_number} onChangeText={(value) => setField('plate_number', value)} maxLength={8} />
      <Field label="Body number" value={values.body_number} onChangeText={(value) => setField('body_number', value)} maxLength={10} />
      <Text style={styles.label}>Body color</Text>
      <Pressable accessibilityRole="button" onPress={openColorPicker} style={styles.colorButton}>
        <View style={[styles.colorPreview, { backgroundColor: values.body_color }]} />
        <Text style={styles.buttonText}>Choose color</Text>
        <Text style={styles.muted}>{values.body_color.toUpperCase()}</Text>
      </Pressable>
      <Field label="Vehicle type" value={values.vehicle_type} onChangeText={(value) => setField('vehicle_type', value)} maxLength={50} />
      <View style={styles.field}>
        <Text style={styles.label}>Registry expiry</Text>
        <Pressable accessibilityRole="button" onPress={openExpiryPicker} style={styles.input}>
          <Text style={styles.dateText}>{values.registry_expiration || 'Choose a date'}</Text>
        </Pressable>
      </View>
      <Text style={styles.muted}>The expiry date is interpreted in Philippine time.</Text>
      <Text style={styles.label}>OR/CR photo (JPEG or PNG, up to 5 MiB)</Text>
      <Pressable accessibilityRole="button" disabled={busy} onPress={openPhotoChoices} style={styles.secondaryButton}>
        <Text style={styles.buttonText}>{photo ? 'Replace photo' : rejectedVehicle ? 'Add replacement photo (optional)' : 'Take or choose a photo'}</Text>
      </Pressable>
      {photo ? <Image source={{ uri: photo.uri }} style={styles.preview} contentFit="contain" /> : null}
      {fieldError ? <Text accessibilityRole="alert" style={styles.error}>{fieldError}</Text> : null}
      {requestError ? <Text accessibilityRole="alert" style={styles.error}>{requestError}</Text> : null}
      {needsStatusCheck ? (
        <Pressable accessibilityRole="button" disabled={checkingStatus} onPress={() => { void recheckStatus(); }} style={styles.secondaryButton}>
          {checkingStatus ? <ActivityIndicator color="#FFFFFF" /> : <Text style={styles.buttonText}>Retry vehicle status</Text>}
        </Pressable>
      ) : null}
      <Pressable accessibilityRole="button" disabled={busy || needsStatusCheck} onPress={handleReview} style={[styles.button, (busy || needsStatusCheck) && styles.disabled]}>
        <Text style={styles.buttonText}>Review before submit</Text>
      </Pressable>
      <Pressable accessibilityRole="button" disabled={busy} onPress={onCancel} style={styles.cancel}>
        <Text style={styles.cancelText}>Cancel</Text>
      </Pressable>
        </>
      )}
      {Platform.OS === 'ios' ? (
        <Modal
          visible={datePickerVisible}
          transparent
          animationType="fade"
          onRequestClose={() => setDatePickerVisible(false)}
        >
          <View style={styles.modalBackdrop}>
            <View style={styles.dateModal}>
              <Text style={styles.modalTitle}>Registry expiry</Text>
              <DateTimePicker
                value={dateDraft}
                mode="date"
                display="spinner"
                minimumDate={localNoonFromDateString(manilaToday())}
                onChange={(_event, selectedDate) => {
                  if (selectedDate) setDateDraft(selectedDate);
                }}
              />
              <View style={styles.modalActions}>
                <Pressable accessibilityRole="button" onPress={() => setDatePickerVisible(false)} style={styles.modalAction}>
                  <Text style={styles.cancelText}>Cancel</Text>
                </Pressable>
                <Pressable accessibilityRole="button" onPress={confirmExpiryDate} style={styles.modalAction}>
                  <Text style={styles.modalConfirmText}>Confirm</Text>
                </Pressable>
              </View>
            </View>
          </View>
        </Modal>
      ) : null}
      <Modal
        visible={colorPickerVisible}
        transparent
        animationType="fade"
        onRequestClose={() => setColorPickerVisible(false)}
      >
        <View style={styles.modalBackdrop}>
          <View style={styles.colorModal}>
            <Text style={styles.modalTitle}>Choose body color</Text>
            <ColorPicker
              key={`${colorPickerSession}:${values.body_color.toUpperCase()}`}
              value={colorDraft}
              onChangeJS={({ hex }) => setColorDraft(pickerRgbHex(hex))}
              style={styles.colorPicker}
            >
              <Panel1 style={styles.colorPanel} />
              <HueSlider style={styles.hueSlider} />
            </ColorPicker>
            <View style={styles.colorPreviewRow}>
              <View style={[styles.largeColorPreview, { backgroundColor: colorDraft }]} />
              <Text style={styles.previewHex}>{pickerRgbHex(colorDraft)}</Text>
            </View>
            <View style={styles.modalActions}>
              <Pressable accessibilityRole="button" onPress={() => setColorPickerVisible(false)} style={styles.modalAction}>
                <Text style={styles.cancelText}>Cancel</Text>
              </Pressable>
              <Pressable accessibilityRole="button" onPress={confirmColor} style={styles.modalAction}>
                <Text style={styles.modalConfirmText}>Confirm</Text>
              </Pressable>
            </View>
          </View>
        </View>
      </Modal>
    </View>
  );
}

function Field({
  label,
  value,
  onChangeText,
  maxLength,
  placeholder,
}: {
  label: string;
  value: string;
  onChangeText: (value: string) => void;
  maxLength: number;
  placeholder?: string;
}) {
  return (
    <View style={styles.field}>
      <Text style={styles.label}>{label}</Text>
      <TextInput
        value={value}
        onChangeText={onChangeText}
        maxLength={maxLength}
        placeholder={placeholder}
        placeholderTextColor="#78AAA4"
        style={styles.input}
        autoCapitalize="characters"
      />
    </View>
  );
}

function ReviewDetail({ label, value, changed }: { label: string; value: string; changed: boolean }) {
  return (
    <View style={styles.reviewRow}>
      <Text style={styles.reviewLabel}>{label}</Text>
      <View style={styles.reviewValueRow}>
        <Text style={styles.reviewValue}>{value}</Text>
        {changed ? <Text style={styles.changedBadge}>Changed</Text> : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  form: { marginTop: 10, borderWidth: 1, borderColor: '#155E58', borderRadius: 12, backgroundColor: '#063B37', padding: 14, gap: 9 },
  heading: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 16 },
  reason: { color: '#F5D9A8', fontFamily: 'Poppins_400Regular', fontSize: 12 },
  field: { gap: 5 },
  label: { color: '#FFFFFF', fontFamily: 'Poppins_500Medium', fontSize: 12 },
  input: { minHeight: 42, borderWidth: 1, borderColor: '#25877D', borderRadius: 8, paddingHorizontal: 10, color: '#FFFFFF', fontFamily: 'Poppins_400Regular', backgroundColor: '#082F2C' },
  colorButton: { minHeight: 46, flexDirection: 'row', alignItems: 'center', gap: 10, borderWidth: 1, borderColor: '#25877D', borderRadius: 8, backgroundColor: '#082F2C', paddingHorizontal: 10 },
  colorPreview: { width: 26, height: 26, borderRadius: 6, borderWidth: 1, borderColor: '#A9D1CC' },
  dateText: { color: '#FFFFFF', fontFamily: 'Poppins_400Regular' },
  modalBackdrop: { flex: 1, justifyContent: 'center', alignItems: 'center', backgroundColor: '#00000099', padding: 20 },
  dateModal: { width: '100%', maxWidth: 390, borderRadius: 14, backgroundColor: '#063B37', padding: 16 },
  colorModal: { width: '100%', maxWidth: 390, borderRadius: 14, backgroundColor: '#063B37', padding: 16, gap: 12 },
  modalTitle: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 16 },
  modalActions: { flexDirection: 'row', justifyContent: 'flex-end', gap: 12, marginTop: 8 },
  modalAction: { minWidth: 84, alignItems: 'center', justifyContent: 'center', borderRadius: 8, backgroundColor: '#0C5C55', paddingHorizontal: 14, paddingVertical: 10 },
  modalConfirmText: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold' },
  colorPicker: { gap: 12 },
  colorPanel: { height: 210, borderRadius: 8 },
  hueSlider: { height: 34, borderRadius: 8 },
  colorPreviewRow: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  largeColorPreview: { width: 40, height: 40, borderRadius: 8, borderWidth: 1, borderColor: '#A9D1CC' },
  previewHex: { color: '#FFFFFF', fontFamily: 'Poppins_500Medium' },
  reviewRow: { gap: 4, borderBottomWidth: 1, borderBottomColor: '#155E58', paddingBottom: 8 },
  reviewLabel: { color: '#A9D1CC', fontFamily: 'Poppins_500Medium', fontSize: 12 },
  reviewValueRow: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 8 },
  reviewValue: { color: '#FFFFFF', fontFamily: 'Poppins_400Regular', fontSize: 14 },
  changedBadge: { color: '#073B37', backgroundColor: '#A7F3D0', overflow: 'hidden', borderRadius: 5, paddingHorizontal: 7, paddingVertical: 2, fontFamily: 'Poppins_500Medium', fontSize: 10 },
  reviewColorSwatch: { width: 24, height: 24, borderWidth: 1, borderColor: '#A9D1CC', borderRadius: 5 },
  reviewPhotoBlock: { gap: 6 },
  reviewPhoto: { width: '100%', height: 190, borderRadius: 8, backgroundColor: '#082F2C' },
  reviewMuted: { color: '#A9D1CC', fontFamily: 'Poppins_400Regular', fontSize: 12 },
  reviewActions: { flexDirection: 'row', gap: 10 },
  muted: { color: '#A9D1CC', fontFamily: 'Poppins_400Regular', fontSize: 11 },
  preview: { width: '100%', height: 190, borderRadius: 8, backgroundColor: '#082F2C' },
  error: { color: '#F5D9A8', fontFamily: 'Poppins_400Regular', fontSize: 12 },
  button: { minHeight: 42, borderRadius: 8, alignItems: 'center', justifyContent: 'center', backgroundColor: '#07877A', padding: 10 },
  secondaryButton: { minHeight: 42, borderRadius: 8, alignItems: 'center', justifyContent: 'center', backgroundColor: '#0C5C55', borderWidth: 1, borderColor: '#25877D', padding: 10 },
  disabled: { opacity: 0.55 },
  buttonText: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 13 },
  cancel: { alignItems: 'center', padding: 8 },
  cancelText: { color: '#A9D1CC', fontFamily: 'Poppins_500Medium', fontSize: 13 },
});
