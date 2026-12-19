import { isAxiosError } from 'axios';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { isSessionRevoked, type ApplicationStatusResponse } from '@/api/authAPI';
import { sendDriverApplicationFollowup } from '@/api/authAPI';
import { useAuth } from '@/hooks/useAuth';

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
  const [actionMessage, setActionMessage] = useState<{ status: string; text: string } | null>(null);
  const sendInFlight = useRef(false);
  const mounted = useRef(false);
  const refreshedTargets = useRef(new Set<string>());

  const details = applicationDetails?.application_status === 'pending'
    ? applicationDetails
    : null;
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

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  useEffect(() => {
    if (
      applicationStatus !== 'pending'
      || !details
      || receivedAt === null
      || canFollowUp
    ) return;

    if (!countdownTarget) {
      const targets = [details.followup_cooldown_until, details.followup_available_at]
        .filter((target): target is string => Boolean(target));
      const allTargetsPassed = targets.length > 0 && targets.every((target) => {
        const remaining = getRemainingMilliseconds(target, details.server_time, receivedAt, now);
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

    const targetKey = `${countdownTarget.kind}:${countdownTarget.timestamp}`;
    const interval = setInterval(() => {
      const currentTime = Date.now();
      setNow(currentTime);
      const remaining = getRemainingMilliseconds(
        countdownTarget.timestamp,
        details.server_time,
        receivedAt,
        currentTime,
      );
      if (remaining !== null && remaining <= 0 && !refreshedTargets.current.has(targetKey)) {
        refreshedTargets.current.add(targetKey);
        void refreshApplicationStatus().catch(() => undefined);
      }
    }, 1000);

    return () => clearInterval(interval);
  }, [
    applicationStatus,
    canFollowUp,
    countdownTarget,
    details,
    now,
    receivedAt,
    refreshApplicationStatus,
  ]);

  const refreshAfterAction = async () => {
    try {
      await refreshApplicationStatus();
    } catch {
      // Revoked sessions are already signed out by the auth flow.
    }
  };

  const handleFollowup = async () => {
    if (sendInFlight.current || !canFollowUp) return;
    sendInFlight.current = true;
    setActionMessage(null);
    setIsSending(true);

    try {
      await sendDriverApplicationFollowup();
      if (mounted.current) setActionMessage({
        status: applicationStatus,
        text: 'Follow-up sent. The admin has been notified.',
      });
      await refreshAfterAction();
    } catch (error) {
      if (isSessionRevoked(error)) {
        await signOut();
        return;
      }

      if (!mounted.current) return;
      if (isAxiosError(error) && error.response?.status === 409) {
        setActionMessage({
          status: applicationStatus,
          text: responseMessage(error) ?? 'This application is not eligible for a follow-up yet.',
        });
        await refreshAfterAction();
      } else if (isAxiosError(error) && error.response?.status === 429) {
        setActionMessage({
          status: applicationStatus,
          text: retryAfterMessage(error.response.headers?.['retry-after']),
        });
        await refreshAfterAction();
      } else if (isAxiosError(error) && error.response?.status === 503) {
        setActionMessage({
          status: applicationStatus,
          text: 'We could not send your follow-up right now. Please try again later.',
        });
      } else {
        setActionMessage({
          status: applicationStatus,
          text: 'Could not send. Check your connection and try again.',
        });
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
        {actionMessage?.status === applicationStatus ? (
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

export default function ApplicationStatusScreen() {
  const { applicationStatus, signOut } = useAuth();
  if (applicationStatus === 'pending') return <PendingApplicationScreen key="pending" />;

  return (
    <SafeAreaView style={styles.screen}>
      <View style={styles.card}>
        <Text style={styles.title}>Application rejected</Text>
        <Pressable accessibilityRole="button" onPress={() => void signOut()} style={styles.button}>
          <Text style={styles.buttonText}>Log out</Text>
        </Pressable>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 22, backgroundColor: '#D3DFEA' },
  card: { width: '100%', maxWidth: 420, alignItems: 'center', padding: 26, borderRadius: 10, backgroundColor: '#FFFFFF' },
  title: { color: '#111111', fontFamily: 'Poppins_600SemiBold', fontSize: 19, textAlign: 'center' },
  explanation: { marginTop: 14, color: '#333333', fontFamily: 'Poppins_400Regular', fontSize: 14, lineHeight: 21, textAlign: 'center' },
  countdown: { marginTop: 18, color: '#333333', fontFamily: 'Poppins_500Medium', fontSize: 13, textAlign: 'center' },
  actionMessage: { marginTop: 14, color: '#333333', fontFamily: 'Poppins_400Regular', fontSize: 13, lineHeight: 19, textAlign: 'center' },
  button: { minHeight: 46, marginTop: 22, paddingHorizontal: 26, alignItems: 'center', justifyContent: 'center', borderRadius: 6, backgroundColor: '#00A99D' },
  buttonPressed: { backgroundColor: '#00988E' },
  buttonDisabled: { opacity: 0.55 },
  buttonText: { color: '#FFFFFF', fontFamily: 'Poppins_500Medium', fontSize: 14 },
  logoutLink: { marginTop: 16, padding: 5 },
  logoutText: { color: '#333333', fontFamily: 'Poppins_500Medium', fontSize: 13, textDecorationLine: 'underline' },
});
