import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  Linking,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import type { BorrowRequestMineItem } from '@/api/borrowingAPI';

interface MyVehicleSectionProps {
  requests: BorrowRequestMineItem[];
  loadedSuccessfully: boolean;
  loading: boolean;
  error: string | null;
  returningRequestId: number | null;
  onRetry: () => void;
  onRefresh: () => void;
  onReturn: (request: BorrowRequestMineItem) => void;
  onOpenPool: () => void;
}

export default function MyVehicleSection({
  requests,
  loadedSuccessfully,
  loading,
  error,
  returningRequestId,
  onRetry,
  onRefresh,
  onReturn,
  onOpenPool,
}: MyVehicleSectionProps) {
  const [openingPhone, setOpeningPhone] = useState(false);
  const currentBorrow = requests.find((item) => item.status === 'approved') ?? null;
  const latestRequest = requests[0] ?? null;

  const callOwner = async (phoneNumber: string) => {
    if (openingPhone) return;
    setOpeningPhone(true);
    try {
      await Linking.openURL(`tel:${phoneNumber}`);
    } catch {
      Alert.alert('Could not open phone', 'Your device could not open the phone app.');
    } finally {
      setOpeningPhone(false);
    }
  };

  if (!loadedSuccessfully) {
    return (
      <View style={styles.initialState}>
        {error ? (
          <>
            <Text style={styles.errorText}>{error}</Text>
            <ActionButton label="Retry" onPress={onRetry} />
          </>
        ) : (
          <>
            <ActivityIndicator size="large" color="#2DD4BF" />
            <Text style={styles.mutedText}>Loading your vehicle status…</Text>
          </>
        )}
      </View>
    );
  }

  const showReturned = !currentBorrow && latestRequest?.status === 'ended';

  return (
    <ScrollView
      style={styles.scroll}
      contentContainerStyle={styles.content}
      refreshControl={(
        <RefreshControl
          refreshing={loading}
          onRefresh={onRefresh}
          tintColor="#2DD4BF"
        />
      )}
    >
      {error ? (
        <View style={styles.inlineNotice}>
          <Text style={styles.errorText}>{error}</Text>
          <Pressable accessibilityRole="button" onPress={onRetry}>
            <Text style={styles.retryText}>Retry</Text>
          </Pressable>
        </View>
      ) : null}

      {currentBorrow ? (
        <View style={styles.card}>
          <View style={styles.vehicleHeader}>
            <Text style={styles.plate}>{currentBorrow.vehicle.plate_number}</Text>
            <View style={[styles.colorSwatch, { backgroundColor: currentBorrow.vehicle.body_color }]} />
          </View>
          <Detail label="Type" value={currentBorrow.vehicle.vehicle_type} />
          <Detail label="Pickup" value={currentBorrow.vehicle.pickup_location ?? 'Not specified'} />
          <Detail
            label="Approved"
            value={currentBorrow.decided_at ? new Date(currentBorrow.decided_at).toLocaleDateString() : 'Date not available'}
          />
          {currentBorrow.owner_message ? <Detail label="Owner message" value={currentBorrow.owner_message} /> : null}
          <Text style={styles.sectionLabel}>Owner</Text>
          <Detail label="Name" value={currentBorrow.owner?.name ?? 'Not available'} />
          <Detail label="Contact number" value={currentBorrow.owner?.contact_number ?? 'Not available'} />
          {currentBorrow.owner?.contact_number ? (
            <ActionButton
              label={openingPhone ? 'Opening phone…' : 'Call owner'}
              onPress={() => void callOwner(currentBorrow.owner!.contact_number)}
              disabled={openingPhone}
              secondary
            />
          ) : null}

          {currentBorrow.return_requested_at ? (
            <View style={styles.returnNotice}>
              <Text style={styles.statusTitle}>Waiting for the owner to confirm the return</Text>
              <Text style={styles.mutedText}>
                Return requested {new Date(currentBorrow.return_requested_at).toLocaleString()}
              </Text>
            </View>
          ) : (
            <>
              <ActionButton
                label="Returned"
                onPress={() => onReturn(currentBorrow)}
                loading={returningRequestId === currentBorrow.request_id}
                disabled={returningRequestId !== null}
              />
              <Text style={styles.mutedText}>
                You can mark the vehicle as returned when you have no trip in progress.
              </Text>
            </>
          )}
        </View>
      ) : showReturned && latestRequest ? (
        <View style={styles.card}>
          <Ionicons name="checkmark-circle-outline" size={34} color="#2DD4BF" />
          <Text style={styles.statusTitle}>Vehicle returned</Text>
          <Detail label="Plate" value={latestRequest.vehicle.plate_number} />
          <Detail
            label="Ended"
            value={latestRequest.ended_at ? new Date(latestRequest.ended_at).toLocaleDateString() : 'Date not available'}
          />
          {latestRequest.return_note ? <Detail label="Owner note" value={latestRequest.return_note} /> : null}
        </View>
      ) : (
        <View style={styles.emptyState}>
          <Ionicons name="car-outline" size={40} color="#2DD4BF" />
          <Text style={styles.statusTitle}>You are not borrowing a vehicle right now.</Text>
          <ActionButton label="View Vehicle Pool" onPress={onOpenPool} />
          <Text style={styles.mutedText}>Details for vehicles you own are coming soon.</Text>
        </View>
      )}
    </ScrollView>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return <Text style={styles.detailText}><Text style={styles.detailLabel}>{label}: </Text>{value}</Text>;
}

function ActionButton({
  label,
  onPress,
  loading = false,
  disabled = false,
  secondary = false,
}: {
  label: string;
  onPress: () => void;
  loading?: boolean;
  disabled?: boolean;
  secondary?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      disabled={disabled || loading}
      onPress={onPress}
      style={[styles.actionButton, secondary && styles.secondaryButton, (disabled || loading) && styles.disabledButton]}
    >
      {loading ? (
        <ActivityIndicator size="small" color="#FFFFFF" />
      ) : (
        <Text style={styles.actionButtonText}>{label}</Text>
      )}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  scroll: { flex: 1 },
  content: { gap: 12, paddingBottom: 24 },
  initialState: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 12, paddingHorizontal: 16 },
  emptyState: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 12, paddingHorizontal: 12, paddingVertical: 48 },
  card: { borderWidth: 1, borderColor: '#155E58', borderRadius: 12, backgroundColor: '#063B37', padding: 14, gap: 9 },
  vehicleHeader: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: 3 },
  plate: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 19 },
  colorSwatch: { width: 24, height: 24, borderRadius: 6, borderWidth: 1, borderColor: '#A9D1CC' },
  detailText: { color: '#E2F2EF', fontFamily: 'Poppins_400Regular', fontSize: 12 },
  detailLabel: { color: '#85B8B1', fontFamily: 'Poppins_500Medium' },
  sectionLabel: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 14, marginTop: 3 },
  statusTitle: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 15, textAlign: 'center' },
  mutedText: { color: '#A9D1CC', fontFamily: 'Poppins_400Regular', fontSize: 12, textAlign: 'center' },
  inlineNotice: { borderRadius: 9, backgroundColor: '#123F3C', padding: 12, gap: 6 },
  errorText: { color: '#F5D9A8', fontFamily: 'Poppins_400Regular', fontSize: 12, textAlign: 'center' },
  retryText: { color: '#2DD4BF', fontFamily: 'Poppins_600SemiBold', fontSize: 12, textAlign: 'center' },
  returnNotice: { borderRadius: 9, backgroundColor: '#0B4944', padding: 12, gap: 5, marginTop: 4 },
  actionButton: { minHeight: 42, borderRadius: 8, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 14, paddingVertical: 10, marginTop: 5, backgroundColor: '#07877A' },
  secondaryButton: { backgroundColor: '#0C5C55', borderWidth: 1, borderColor: '#25877D' },
  disabledButton: { opacity: 0.5 },
  actionButtonText: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 13 },
});
