import { isAxiosError } from 'axios';
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  BackHandler,
  KeyboardAvoidingView,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import {
  isSessionRevoked,
  resubmitDriverApplication,
  sendDriverApplicationFollowup,
  type ApplicationStatusResponse,
  type DriverApplicationResubmitRequest,
} from '@/api/authAPI';
import LicenseExpiryPicker from '@/components/LicenseExpiryPicker';
import LicensePhotoPicker from '@/components/LicensePhotoPicker';
import SelfieCameraPicker from '@/components/SelfieCameraPicker';
import { useAuth } from '@/hooks/useAuth';
import type { LicensePhoto } from '@/types/licensePhoto';
import {
  driverFieldFromUnknown,
  friendlyDuplicate,
  validateDriverProfileFields,
  type DriverFieldErrors,
  type DriverFieldName,
  type DriverProfileFields,
} from '@/utils/driverFieldValidation';

type CountdownTarget = {
  kind: 'cooldown' | 'available';
  timestamp: string;
  remainingMs: number;
};

function getRemainingMilliseconds(
  target: string | null,
  serverTime: string,
  receivedAt: number,
  now: number,
): number | null {
  if (!target) return null;
  const targetTime = Date.parse(target);
  const serverTimeValue = Date.parse(serverTime);
  if (!Number.isFinite(targetTime) || !Number.isFinite(serverTimeValue)) return null;
  return targetTime - serverTimeValue - (now - receivedAt);
}

function getCountdownTarget(
  details: ApplicationStatusResponse,
  receivedAt: number,
  now: number,
): CountdownTarget | null {
  const cooldownRemaining = getRemainingMilliseconds(
    details.followup_cooldown_until,
    details.server_time,
    receivedAt,
    now,
  );
  if (cooldownRemaining !== null && cooldownRemaining > 0 && details.followup_cooldown_until) {
    return { kind: 'cooldown', timestamp: details.followup_cooldown_until, remainingMs: cooldownRemaining };
  }

  const availableRemaining = getRemainingMilliseconds(
    details.followup_available_at,
    details.server_time,
    receivedAt,
    now,
  );
  if (availableRemaining !== null && availableRemaining > 0 && details.followup_available_at) {
    return { kind: 'available', timestamp: details.followup_available_at, remainingMs: availableRemaining };
  }
  return null;
}

function formatCooldown(remainingMs: number): string {
  const totalSeconds = Math.max(0, Math.ceil(remainingMs / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}:${String(seconds).padStart(2, '0')}`;
}

function formatAvailabilityWait(remainingMs: number): string {
  const totalMinutes = Math.max(1, Math.ceil(remainingMs / 60_000));
  if (remainingMs < 60 * 60 * 1000) return `${totalMinutes} minute${totalMinutes === 1 ? '' : 's'}`;
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  const hourText = `${hours} hour${hours === 1 ? '' : 's'}`;
  return minutes > 0 ? `${hourText} ${minutes} minute${minutes === 1 ? '' : 's'}` : hourText;
}

function retryAfterMessage(value: unknown): string {
  const seconds = Number(value);
  if (!Number.isFinite(seconds) || seconds < 1) return 'Please wait before trying again.';
  const totalSeconds = Math.ceil(seconds);
  const wait = totalSeconds >= 60
    ? `${Math.ceil(totalSeconds / 60)} minute${Math.ceil(totalSeconds / 60) === 1 ? '' : 's'}`
    : `${totalSeconds} second${totalSeconds === 1 ? '' : 's'}`;
  return `Please wait ${wait} before trying again.`;
}

function responseMessage(error: unknown): string | null {
  if (!isAxiosError<{ error?: { message?: unknown } }>(error)) return null;
  const message = error.response?.data?.error?.message;
  return typeof message === 'string' && message.trim() ? message : null;
}

function PendingApplicationScreen() {
  const {
    applicationStatus,
    applicationDetails,
    applicationDetailsReceivedAt,
    refreshApplicationStatus,
    signOut,
  } = useAuth();
  const [now, setNow] = useState(() => Date.now());
  const [isSending, setIsSending] = useState(false);
  const [actionMessage, setActionMessage] = useState<{
    status: string;
    text: string;
    receivedAt: number | null;
  } | null>(null);
  const sendInFlight = useRef(false);
  const mounted = useRef(false);
  const refreshedTargets = useRef(new Set<string>());

  const details = applicationDetails?.application_status === 'pending'
    ? applicationDetails
    : null;
  const serverTime = details?.server_time ?? null;
  const cooldownUntil = details?.followup_cooldown_until ?? null;
  const availableAt = details?.followup_available_at ?? null;
  const receivedAt = details ? applicationDetailsReceivedAt : null;
  const canFollowUp = details?.can_follow_up === true;
  const cooldownRemaining = details && receivedAt !== null
    ? getRemainingMilliseconds(details.followup_cooldown_until, details.server_time, receivedAt, now)
    : null;
  const availableRemaining = details && receivedAt !== null
    ? getRemainingMilliseconds(details.followup_available_at, details.server_time, receivedAt, now)
    : null;
  const countdownTarget = details && receivedAt !== null
    ? getCountdownTarget(details, receivedAt, now)
    : null;
  const targetKind = countdownTarget?.kind ?? null;
  const targetTimestamp = countdownTarget?.timestamp ?? null;

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  useEffect(() => {
    if (applicationStatus !== 'pending' || !serverTime || receivedAt === null || canFollowUp) return;

    if (!targetKind || !targetTimestamp) {
      const targets = [cooldownUntil, availableAt]
        .filter((target): target is string => Boolean(target));
      const allTargetsPassed = targets.length > 0 && targets.every((target) => {
        const remaining = getRemainingMilliseconds(target, serverTime, receivedAt, Date.now());
        return remaining !== null && remaining <= 0;
      });
      if (allTargetsPassed) {
        const key = `passed:${targets.join('|')}`;
        if (!refreshedTargets.current.has(key)) {
          refreshedTargets.current.add(key);
          void refreshApplicationStatus().catch(() => undefined);
        }
      }
      return;
    }

    const targetKey = `${targetKind}:${targetTimestamp}`;
    const interval = setInterval(() => {
      const currentTime = Date.now();
      setNow(currentTime);
      const remaining = getRemainingMilliseconds(
        targetTimestamp,
        serverTime,
        receivedAt,
        currentTime,
      );
      if (remaining !== null && remaining <= 0 && !refreshedTargets.current.has(targetKey)) {
        refreshedTargets.current.add(targetKey);
        const allTargetsKey = `passed:${[cooldownUntil, availableAt]
          .filter((target): target is string => Boolean(target))
          .join('|')}`;
        refreshedTargets.current.add(allTargetsKey);
        void refreshApplicationStatus().catch(() => undefined);
      }
    }, 1000);

    return () => clearInterval(interval);
  }, [
    applicationStatus,
    availableAt,
    canFollowUp,
    cooldownUntil,
    receivedAt,
    refreshApplicationStatus,
    serverTime,
    targetKind,
    targetTimestamp,
  ]);

  const refreshAfterAction = async () => {
    try {
      await refreshApplicationStatus();
    } catch {
      // Revoked sessions are already signed out by the auth flow.
    }
  };

  const showActionMessage = (text: string) => {
    setActionMessage({ status: applicationStatus, text, receivedAt: applicationDetailsReceivedAt });
  };

  const handleFollowup = async () => {
    if (sendInFlight.current || !canFollowUp) return;
    sendInFlight.current = true;
    setActionMessage(null);
    setIsSending(true);

    try {
      await sendDriverApplicationFollowup();
      if (mounted.current) showActionMessage('Follow-up sent. The admin has been notified.');
      await refreshAfterAction();
    } catch (error) {
      if (isSessionRevoked(error)) {
        await signOut();
        return;
      }

      if (!mounted.current) return;
      if (isAxiosError(error) && error.response?.status === 409) {
        showActionMessage(responseMessage(error) ?? 'This application is not eligible for a follow-up yet.');
        await refreshAfterAction();
      } else if (isAxiosError(error) && error.response?.status === 429) {
        showActionMessage(retryAfterMessage(error.response.headers?.['retry-after']));
        await refreshAfterAction();
      } else if (isAxiosError(error) && error.response?.status === 503) {
        showActionMessage('We could not send your follow-up right now. Please try again later.');
      } else {
        showActionMessage('Could not send. Check your connection and try again.');
      }
    } finally {
      sendInFlight.current = false;
      if (mounted.current) setIsSending(false);
    }
  };

  let availabilityMessage = '';
  if (!canFollowUp && cooldownRemaining !== null && cooldownRemaining > 0) {
    availabilityMessage = `You can send another follow-up in ${formatCooldown(cooldownRemaining)}`;
  } else if (!canFollowUp && availableRemaining !== null && availableRemaining > 0) {
    availabilityMessage = `You can send a follow-up in about ${formatAvailabilityWait(availableRemaining)}`;
  }

  return (
    <SafeAreaView style={styles.screen}>
      <View style={styles.card}>
        <Text style={styles.title}>Application pending</Text>
        <Text style={styles.explanation}>
          Your driver application is being reviewed. You will be able to use the app as soon as it is approved.
        </Text>
        {availabilityMessage ? <Text style={styles.countdown}>{availabilityMessage}</Text> : null}
        {actionMessage?.status === applicationStatus
        && !(canFollowUp && applicationDetailsReceivedAt !== actionMessage.receivedAt) ? (
          <Text accessibilityRole="alert" style={styles.actionMessage}>{actionMessage.text}</Text>
        ) : null}
        <Pressable
          accessibilityRole="button"
          accessibilityState={{ disabled: !canFollowUp || isSending }}
          disabled={!canFollowUp || isSending}
          onPress={() => void handleFollowup()}
          style={({ pressed }) => [
            styles.button,
            pressed && canFollowUp && !isSending ? styles.buttonPressed : null,
            (!canFollowUp || isSending) ? styles.buttonDisabled : null,
          ]}
        >
          {isSending ? (
            <ActivityIndicator color="#FFFFFF" />
          ) : (
            <Text style={styles.buttonText}>Send follow-up</Text>
          )}
        </Pressable>
        <Pressable accessibilityRole="button" onPress={() => void signOut()} hitSlop={8} style={styles.logoutLink}>
          <Text style={styles.logoutText}>Log out</Text>
        </Pressable>
      </View>
    </SafeAreaView>
  );
}

function rejectedPrefillIsComplete(details: ApplicationStatusResponse | null): details is ApplicationStatusResponse {
  return Boolean(
    details?.application_status === 'rejected'
    && details.first_name?.trim()
    && details.last_name?.trim()
    && details.contact_number?.trim()
    && details.license_num?.trim()
    && details.license_expiry?.trim(),
  );
}

function valuesFromDetails(details: ApplicationStatusResponse): DriverProfileFields {
  const username = details.username ?? '';
  const usernameIsPhone = username.trim() !== ''
    && username.trim() === (details.contact_number ?? '').trim();
  return {
    first_name: details.first_name ?? '',
    last_name: details.last_name ?? '',
    contact_number: details.contact_number ?? '',
    username: usernameIsPhone ? '' : username,
    email: details.email ?? '',
    license_num: details.license_num ?? '',
    license_expiry: details.license_expiry ?? '',
  };
}

type EditableDriverField = Exclude<DriverFieldName, 'password' | 'confirm_password'>;

function ResubmitApplicationForm({
  initialDetails,
  onBack,
  onSuccess,
}: {
  initialDetails: ApplicationStatusResponse;
  onBack: () => void;
  onSuccess: () => void;
}) {
  const { refreshApplicationStatus, signOut } = useAuth();
  const [prefill] = useState(() => valuesFromDetails(initialDetails));
  const [values, setValues] = useState(prefill);
  const [fieldErrors, setFieldErrors] = useState<DriverFieldErrors>({});
  const [banner, setBanner] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [licensePhoto, setLicensePhoto] = useState<LicensePhoto | null>(null);
  const [selfiePhoto, setSelfiePhoto] = useState<LicensePhoto | null>(null);
  const [licensePhotoConsent, setLicensePhotoConsent] = useState(false);
  const [needsStatusCheck, setNeedsStatusCheck] = useState(false);
  const [checkingStatus, setCheckingStatus] = useState(false);
  const submitInFlight = useRef(false);
  const mounted = useRef(false);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  useEffect(() => {
    const subscription = BackHandler.addEventListener('hardwareBackPress', () => {
      if (isSubmitting || needsStatusCheck) return true;
      onBack();
      return true;
    });
    return () => subscription.remove();
  }, [isSubmitting, needsStatusCheck, onBack]);

  const updateField = (field: EditableDriverField, value: string) => {
    setValues((current) => ({ ...current, [field]: value }));
    setFieldErrors((current) => ({ ...current, [field]: undefined }));
    if (banner) setBanner('');
  };

  const refreshStatusSafely = async () => {
    try {
      return await refreshApplicationStatus();
    } catch {
      // Revoked sessions are signed out by the shared auth flow.
      return null;
    }
  };

  const retryStatusCheck = async () => {
    setCheckingStatus(true);
    const status = await refreshStatusSafely();
    if (!mounted.current) return;
    if (status === 'rejected' || status === 'pending') {
      setNeedsStatusCheck(false);
      if (status === 'rejected') setBanner('The application is still rejected. Review the details and try again.');
    } else {
      setBanner('Could not confirm your application status. Check your connection and retry before submitting again.');
    }
    setCheckingStatus(false);
  };

  const buildChangedPayload = (): DriverApplicationResubmitRequest => {
    const payload: DriverApplicationResubmitRequest = {};
    const textFields: ('first_name' | 'last_name' | 'contact_number' | 'license_num')[] = [
      'first_name', 'last_name', 'contact_number', 'license_num',
    ];
    textFields.forEach((field) => {
      const current = values[field].trim();
      if (current !== prefill[field].trim()) payload[field] = current;
    });

    const currentEmail = values.email.trim();
    const originalEmail = prefill.email.trim();
    if (currentEmail !== originalEmail) payload.email = currentEmail ? currentEmail.toLowerCase() : null;

    const currentUsername = values.username.trim();
    if (currentUsername.toLowerCase() !== prefill.username.trim().toLowerCase()) {
      payload.username = currentUsername || null;
    }

    const currentExpiry = values.license_expiry.trim();
    if (currentExpiry !== prefill.license_expiry.trim()) {
      payload.license_expiry = `${currentExpiry}T00:00:00+08:00`;
    }
    return payload;
  };

  const handleSubmit = async () => {
    if (submitInFlight.current || needsStatusCheck) return;
    submitInFlight.current = true;
    setFieldErrors({});
    setBanner('');
    setIsSubmitting(true);

    try {
      if (initialDetails.has_selfie === false && !selfiePhoto) {
        setBanner('Take a selfie before resubmitting your application.');
        return;
      }
      if ((licensePhoto || selfiePhoto) && !licensePhotoConsent) {
        setBanner('Please agree to the photo consent before submitting.');
        return;
      }
      const validationErrors = validateDriverProfileFields(values);
      if (Object.keys(validationErrors).length > 0) {
        setFieldErrors(validationErrors);
        return;
      }

      await resubmitDriverApplication(buildChangedPayload(), licensePhoto, selfiePhoto);
      const status = await refreshStatusSafely();
      if (!mounted.current) return;
      if (status === 'pending') {
        onSuccess();
      } else {
        setNeedsStatusCheck(true);
        setBanner('Your resubmission was received, but we could not confirm its status. Retry the status check.');
      }
    } catch (error) {
      if (isSessionRevoked(error)) {
        await signOut();
        return;
      }

      if (!mounted.current) return;
      const message = responseMessage(error) ?? '';
      const isConflict = isAxiosError(error) && error.response?.status === 409;
      const isUncertainNetworkFailure = isAxiosError(error) && !error.response;
      if (isConflict || isUncertainNetworkFailure) {
        const status = await refreshStatusSafely();
        if (!mounted.current) return;
        if (status !== 'rejected' && status !== 'pending') {
          setNeedsStatusCheck(true);
          setBanner('Could not confirm your application status. Retry the status check before submitting again.');
          return;
        }
        if (status === 'pending') return;
        setNeedsStatusCheck(false);
        if (isUncertainNetworkFailure) {
          setBanner('The application is still rejected. The resubmission may have gone through; review the details before trying again.');
          return;
        }
        const duplicate = friendlyDuplicate(message);
        if (duplicate) {
          setFieldErrors({ [duplicate.field]: duplicate.message });
        } else {
          setBanner(message || 'This application could not be resubmitted.');
        }
      } else if (isAxiosError(error) && error.response?.status === 422) {
        const details = error.response.data?.error?.details;
        const mappedErrors: DriverFieldErrors = {};
        let hasUnmappedError = false;
        if (Array.isArray(details)) {
          details.forEach((item: { field?: unknown; message?: unknown }) => {
            const field = driverFieldFromUnknown(item.field);
            if (field && field !== 'password' && field !== 'confirm_password' && typeof item.message === 'string') {
              mappedErrors[field] = item.message;
            } else {
              hasUnmappedError = true;
            }
          });
        }
        if (Object.keys(mappedErrors).length > 0) setFieldErrors(mappedErrors);
        if (hasUnmappedError || Object.keys(mappedErrors).length === 0) {
          setBanner(message || 'Please review the application details and try again.');
        }
      } else if (isAxiosError(error) && error.response?.status === 413) {
        setBanner('Photo too large. Choose or take a photo that is 5 MiB or smaller.');
      } else if (isAxiosError(error) && error.response?.status === 429) {
        setBanner(retryAfterMessage(error.response.headers?.['retry-after']));
      } else if (isAxiosError(error) && error.response?.status === 503) {
        setBanner(responseMessage(error) ?? 'Photo upload is temporarily unavailable. Please try again later.');
      } else {
        setBanner(message || 'Could not submit your application. Please try again.');
      }
    } finally {
      submitInFlight.current = false;
      if (mounted.current) setIsSubmitting(false);
    }
  };

  const renderField = (
    field: EditableDriverField,
    label: string,
    options: {
      keyboardType?: 'default' | 'email-address' | 'number-pad' | 'numbers-and-punctuation';
      maxLength?: number;
      optional?: boolean;
      placeholder?: string;
    } = {},
  ) => (
    <View key={field} style={styles.fieldBlock}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <TextInput
        accessibilityLabel={label}
        autoCapitalize={field === 'first_name' || field === 'last_name'
          ? 'words'
          : field === 'license_num' ? 'characters' : 'none'}
        autoCorrect={false}
        keyboardType={options.keyboardType ?? 'default'}
        maxLength={options.maxLength}
        onChangeText={(value) => {
          const normalizedValue = field === 'contact_number'
            ? value.replace(/\D/g, '').slice(0, 11)
            : field === 'license_expiry' ? value.slice(0, 10) : value;
          updateField(field, normalizedValue);
        }}
        placeholder={options.placeholder ?? (options.optional ? 'Optional' : '')}
        placeholderTextColor="#73777A"
        style={[styles.input, fieldErrors[field] ? styles.inputError : null]}
        value={values[field]}
      />
      {fieldErrors[field] ? <Text style={styles.fieldError}>{fieldErrors[field]}</Text> : null}
    </View>
  );

  return (
    <SafeAreaView style={styles.screen}>
      <KeyboardAvoidingView style={styles.keyboardView} behavior="padding">
        <ScrollView contentContainerStyle={styles.formScroll} keyboardShouldPersistTaps="handled" keyboardDismissMode="none">
          <View style={styles.formCard}>
            <Text style={styles.title}>Resubmit application</Text>
            <Text style={styles.explanation}>Update the details you want changed, then send your application for review again.</Text>
            {renderField('first_name', 'First name', { maxLength: 50 })}
            {renderField('last_name', 'Last name', { maxLength: 50 })}
            {renderField('contact_number', 'Phone number', { keyboardType: 'number-pad', maxLength: 11 })}
            {renderField('username', 'Username (optional)', {
              maxLength: 30,
              optional: true,
              placeholder: initialDetails.username?.trim() === initialDetails.contact_number?.trim()
                ? 'Optional, defaults to your phone number'
                : 'Optional',
            })}
            <Text style={styles.formHint}>Leave username blank to omit a username change.</Text>
            {renderField('email', 'Email (optional)', { keyboardType: 'email-address', optional: true })}
            <Text style={styles.formHint}>Leave email blank to clear it.</Text>
            {renderField('license_num', 'License number', { maxLength: 13 })}
            <LicenseExpiryPicker
              value={values.license_expiry}
              onChange={(value) => updateField('license_expiry', value)}
              error={fieldErrors.license_expiry}
            />
            <LicensePhotoPicker
              photo={licensePhoto}
              onPhotoChange={setLicensePhoto}
              consentAccepted={licensePhotoConsent}
              onConsentChange={setLicensePhotoConsent}
              required={false}
            />
            <SelfieCameraPicker
              photo={selfiePhoto}
              onPhotoChange={setSelfiePhoto}
              onConsentReset={() => setLicensePhotoConsent(false)}
              required={initialDetails.has_selfie === false}
              hasSelfieOnFile={initialDetails.has_selfie === true}
            />
            {banner ? <Text accessibilityRole="alert" style={styles.errorBanner}>{banner}</Text> : null}
            <Pressable
              accessibilityRole="button"
              disabled={isSubmitting || needsStatusCheck}
              onPress={() => void handleSubmit()}
              style={[styles.button, isSubmitting ? styles.buttonDisabled : null]}
            >
              {isSubmitting ? <ActivityIndicator color="#FFFFFF" /> : <Text style={styles.buttonText}>Resubmit</Text>}
            </Pressable>
            {needsStatusCheck ? (
              <Pressable accessibilityRole="button" disabled={checkingStatus} onPress={() => void retryStatusCheck()} style={styles.secondaryButton}>
                {checkingStatus ? <ActivityIndicator color="#007F86" /> : <Text style={styles.secondaryButtonText}>Retry application status</Text>}
              </Pressable>
            ) : null}
            <Pressable accessibilityRole="button" disabled={isSubmitting || needsStatusCheck} onPress={onBack} style={styles.logoutLink}>
              <Text style={styles.logoutText}>Back to application summary</Text>
            </Pressable>
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

function RejectedApplicationScreen() {
  const { applicationDetails, refreshApplicationStatus, signOut } = useAuth();
  const details = applicationDetails?.application_status === 'rejected' ? applicationDetails : null;
  const hasPrefill = rejectedPrefillIsComplete(details);
  const [isLoadingDetails, setIsLoadingDetails] = useState(() => !hasPrefill);
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [formPrefill, setFormPrefill] = useState<ApplicationStatusResponse | null>(null);
  const refreshAttempted = useRef(false);
  const mounted = useRef(false);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  const refreshDetails = useCallback(async () => {
    try {
      await refreshApplicationStatus();
    } catch {
      // Revoked sessions are signed out by the shared auth flow.
    }
  }, [refreshApplicationStatus]);

  useEffect(() => {
    if (hasPrefill || refreshAttempted.current) return;
    refreshAttempted.current = true;
    void refreshDetails().finally(() => {
      if (mounted.current) setIsLoadingDetails(false);
    });
  }, [hasPrefill, refreshDetails]);

  const retryDetails = async () => {
    setIsLoadingDetails(true);
    await refreshDetails();
    if (mounted.current) setIsLoadingDetails(false);
  };

  const openForm = () => {
    if (!hasPrefill || !details) return;
    setFormPrefill(details);
    setIsFormOpen(true);
  };
  const closeForm = useCallback(() => {
    setIsFormOpen(false);
    setFormPrefill(null);
  }, []);

  if (isFormOpen && formPrefill) {
    return (
      <ResubmitApplicationForm
        initialDetails={formPrefill}
        onBack={closeForm}
        onSuccess={closeForm}
      />
    );
  }

  return (
    <SafeAreaView style={styles.screen}>
      <View style={styles.card}>
        <Text style={styles.title}>Application rejected</Text>
        {details?.rejection_reason ? <Text style={styles.explanation}>{details.rejection_reason}</Text> : null}
        {!hasPrefill ? (
          <>
            <Text style={styles.formHint}>
              {isLoadingDetails ? 'Loading application details…' : 'Application details could not be loaded.'}
            </Text>
            {!isLoadingDetails ? (
              <Pressable accessibilityRole="button" onPress={() => void retryDetails()} style={styles.secondaryButton}>
                <Text style={styles.secondaryButtonText}>Retry</Text>
              </Pressable>
            ) : null}
          </>
        ) : (
          <Pressable accessibilityRole="button" onPress={openForm} style={styles.button}>
            <Text style={styles.buttonText}>Resubmit application</Text>
          </Pressable>
        )}
        <Pressable accessibilityRole="button" onPress={() => void signOut()} hitSlop={8} style={styles.logoutLink}>
          <Text style={styles.logoutText}>Cancel</Text>
        </Pressable>
        <Text style={styles.formHint}>Cancel logs you out and returns you to sign in.</Text>
      </View>
    </SafeAreaView>
  );
}

export default function ApplicationStatusScreen() {
  const { applicationStatus } = useAuth();
  if (applicationStatus === 'pending') return <PendingApplicationScreen key="pending" />;
  return <RejectedApplicationScreen key="rejected" />;
}

const styles = StyleSheet.create({
  screen: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 22, backgroundColor: '#D3DFEA' },
  card: { width: '100%', maxWidth: 420, alignItems: 'center', padding: 26, borderRadius: 10, backgroundColor: '#FFFFFF' },
  keyboardView: { flex: 1, width: '100%' },
  formScroll: { flexGrow: 1, justifyContent: 'center', paddingVertical: 18 },
  formCard: { width: '100%', maxWidth: 460, alignSelf: 'center', padding: 20, borderRadius: 10, backgroundColor: '#FFFFFF' },
  title: { color: '#111111', fontFamily: 'Poppins_600SemiBold', fontSize: 19, textAlign: 'center' },
  explanation: { marginTop: 14, color: '#333333', fontFamily: 'Poppins_400Regular', fontSize: 14, lineHeight: 21, textAlign: 'center' },
  countdown: { marginTop: 18, color: '#333333', fontFamily: 'Poppins_500Medium', fontSize: 13, textAlign: 'center' },
  actionMessage: { marginTop: 14, color: '#333333', fontFamily: 'Poppins_400Regular', fontSize: 13, lineHeight: 19, textAlign: 'center' },
  fieldBlock: { marginTop: 13 },
  fieldLabel: { marginBottom: 6, color: '#111111', fontFamily: 'Poppins_500Medium', fontSize: 12 },
  input: { minHeight: 44, paddingHorizontal: 12, borderWidth: 1, borderColor: '#A9ADB0', borderRadius: 7, color: '#111111', fontFamily: 'Poppins_400Regular', fontSize: 13 },
  inputError: { borderColor: '#FF8D8D' },
  fieldError: { marginTop: 4, color: '#F04444', fontFamily: 'Poppins_400Regular', fontSize: 11 },
  formHint: { marginTop: 7, color: '#73777A', fontFamily: 'Poppins_400Regular', fontSize: 11, lineHeight: 16, textAlign: 'center' },
  errorBanner: { marginTop: 14, color: '#F04444', fontFamily: 'Poppins_400Regular', fontSize: 12, lineHeight: 18, textAlign: 'center' },
  button: { minHeight: 46, marginTop: 22, paddingHorizontal: 26, alignItems: 'center', justifyContent: 'center', borderRadius: 6, backgroundColor: '#00A99D' },
  secondaryButton: { minHeight: 42, marginTop: 12, paddingHorizontal: 22, alignItems: 'center', justifyContent: 'center', borderRadius: 6, borderWidth: 1, borderColor: '#00A99D' },
  secondaryButtonText: { color: '#007F77', fontFamily: 'Poppins_500Medium', fontSize: 13 },
  buttonPressed: { backgroundColor: '#00988E' },
  buttonDisabled: { opacity: 0.55 },
  buttonText: { color: '#FFFFFF', fontFamily: 'Poppins_500Medium', fontSize: 14 },
  logoutLink: { marginTop: 16, padding: 5 },
  logoutText: { color: '#333333', fontFamily: 'Poppins_500Medium', fontSize: 13, textDecorationLine: 'underline' },
});
