import {
  ActivityIndicator,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import type { OwnedVehicleItem } from '@/api/borrowingAPI';

interface MyOwnedVehicleSectionProps {
  vehicle: OwnedVehicleItem;
  pickupLocation: string;
  onPickupLocationChange: (value: string) => void;
  action: 'listing' | 'unlisting' | null;
  refreshing: boolean;
  error: string | null;
  onRefresh: () => void;
  onRetry: () => void;
  onList: () => void;
  onUnlist: () => void;
}

export default function MyOwnedVehicleSection({
  vehicle,
  pickupLocation,
  onPickupLocationChange,
  action,
  refreshing,
  error,
  onRefresh,
  onRetry,
  onList,
  onUnlist,
}: MyOwnedVehicleSectionProps) {
  const trimmedPickupLocation = pickupLocation.trim();
  const isVerified = vehicle.verification_status === 'verified';
  const hasAssignment = vehicle.lent_out !== null;

  return (
    <ScrollView
      style={styles.scroll}
      contentContainerStyle={styles.content}
      refreshControl={(
        <RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#2DD4BF" />
      )}
    >
      {error ? (
        <View style={styles.inlineNotice}>
          <Text style={styles.errorText}>{error}</Text>
          <Pressable accessibilityRole="button" onPress={onRetry}>
            <Text style={styles.retryText}>Retry vehicle status</Text>
          </Pressable>
        </View>
      ) : null}

      <View style={styles.card}>
        <View style={styles.vehicleHeader}>
          <Text style={styles.plate}>{vehicle.plate_number}</Text>
          <View style={[styles.colorSwatch, { backgroundColor: vehicle.body_color }]} />
        </View>
        <Detail label="Body number" value={vehicle.body_number} />
        <Detail label="Type" value={vehicle.vehicle_type} />
        <Detail label="Condition" value={vehicle.condition} />
        <View style={styles.statusBadge}>
          <Text style={styles.statusText}>{vehicle.verification_status}</Text>
        </View>
        <Detail label="Pickup" value={vehicle.pickup_location ?? 'Not specified'} />
        <Detail
          label="Route"
          value={vehicle.last_trip_route
            ? `${vehicle.last_trip_route.origin_name} to ${vehicle.last_trip_route.destination_name}`
            : 'Route not available yet'}
        />

        {hasAssignment && vehicle.lent_out ? (
          <View style={styles.lentNotice}>
            <Text style={styles.statusTitle}>Unavailable - in use</Text>
            <Detail label="Borrower" value={vehicle.lent_out.borrower_name} />
            {vehicle.lent_out.lent_since ? (
              <Detail label="Lent since" value={new Date(vehicle.lent_out.lent_since).toLocaleDateString()} />
            ) : null}
            {vehicle.lent_out.return_requested_at ? (
              <Text style={styles.returnText}>Return requested</Text>
            ) : null}
          </View>
        ) : !isVerified ? null : (
          <View style={styles.listingControls}>
            {vehicle.is_listed_for_borrow ? (
              <Text style={styles.listedText}>Listed</Text>
            ) : null}
            <Text style={styles.inputLabel}>Pickup location</Text>
            <TextInput
              accessibilityLabel="Pickup location"
              value={pickupLocation}
              onChangeText={onPickupLocationChange}
              placeholder="Enter pickup location"
              placeholderTextColor="#78AAA4"
              maxLength={120}
              editable={action === null}
              style={styles.input}
            />
            <Text style={styles.mutedText}>1 to 120 characters</Text>
            <ActionButton
              label={vehicle.is_listed_for_borrow ? 'Update pickup location' : 'List for borrowing'}
              loading={action === 'listing'}
              disabled={action !== null || trimmedPickupLocation.length === 0}
              onPress={onList}
            />
            {vehicle.is_listed_for_borrow ? (
              <ActionButton
                label="Unlist"
                loading={action === 'unlisting'}
                disabled={action !== null}
                onPress={onUnlist}
                secondary
              />
            ) : null}
          </View>
        )}
      </View>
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
  card: { borderWidth: 1, borderColor: '#155E58', borderRadius: 12, backgroundColor: '#063B37', padding: 14, gap: 9 },
  vehicleHeader: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  plate: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 19 },
  colorSwatch: { width: 24, height: 24, borderRadius: 6, borderWidth: 1, borderColor: '#A9D1CC' },
  detailText: { color: '#E2F2EF', fontFamily: 'Poppins_400Regular', fontSize: 12 },
  detailLabel: { color: '#85B8B1', fontFamily: 'Poppins_500Medium' },
  statusBadge: { alignSelf: 'flex-start', paddingHorizontal: 10, paddingVertical: 4, borderRadius: 12, backgroundColor: '#0B4944' },
  statusText: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 12, textTransform: 'capitalize' },
  statusTitle: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 15 },
  returnText: { color: '#F5D9A8', fontFamily: 'Poppins_500Medium', fontSize: 12 },
  listedText: { color: '#2DD4BF', fontFamily: 'Poppins_600SemiBold', fontSize: 13 },
  listingControls: { gap: 6, marginTop: 5 },
  inputLabel: { color: '#E2F2EF', fontFamily: 'Poppins_500Medium', fontSize: 12 },
  input: { minHeight: 44, borderWidth: 1, borderColor: '#25877D', borderRadius: 8, paddingHorizontal: 12, color: '#FFFFFF', backgroundColor: '#042F2E', fontFamily: 'Poppins_400Regular', fontSize: 13 },
  mutedText: { color: '#A9D1CC', fontFamily: 'Poppins_400Regular', fontSize: 11 },
  lentNotice: { borderRadius: 9, backgroundColor: '#0B4944', padding: 12, gap: 6, marginTop: 4 },
  inlineNotice: { borderRadius: 9, backgroundColor: '#123F3C', padding: 12, gap: 6 },
  errorText: { color: '#F5D9A8', fontFamily: 'Poppins_400Regular', fontSize: 12 },
  retryText: { color: '#2DD4BF', fontFamily: 'Poppins_600SemiBold', fontSize: 12 },
  actionButton: { minHeight: 42, borderRadius: 8, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 14, paddingVertical: 10, marginTop: 5, backgroundColor: '#07877A' },
  secondaryButton: { backgroundColor: '#0C5C55', borderWidth: 1, borderColor: '#25877D' },
  disabledButton: { opacity: 0.5 },
  actionButtonText: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 13 },
});
