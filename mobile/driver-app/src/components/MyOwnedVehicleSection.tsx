import { useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Keyboard,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import type { IncomingBorrowRequestItem, OwnedVehicleItem } from '@/api/borrowingAPI';
import type { VehicleRegistrationStatusResponse } from '@/api/vehicleRegistrationAPI';
import VehicleRegistrationForm, {
  type RegistrationPhoto,
  type RegistrationValues,
} from '@/components/VehicleRegistrationForm';

type OwnerAction = 'listing' | 'unlisting' | 'approving' | 'rejecting' | 'confirming-return' | null;

interface MyOwnedVehicleSectionProps {
  vehicle: OwnedVehicleItem;
  pickupLocation: string;
  onPickupLocationChange: (value: string) => void;
  action: OwnerAction;
  actionRequestId: number | null;
  refreshing: boolean;
  error: string | null;
  incomingRequests: IncomingBorrowRequestItem[];
  incomingTotal: number;
  incomingLoadedCount: number;
  hasMoreIncoming: boolean;
  incomingLoading: boolean;
  incomingLoadedSuccessfully: boolean;
  incomingError: string | null;
  requestMessages: Record<number, string>;
  returnNote: string;
  onReturnNoteChange: (value: string) => void;
  onRequestMessageChange: (requestId: number, value: string) => void;
  onRefresh: () => void;
  onRetry: () => void;
  onRetryIncoming: () => void;
  onLoadMoreIncoming: () => void;
  onList: () => void;
  onUnlist: () => void;
  onApprove: (requestId: number) => void;
  onReject: (requestId: number) => void;
  onConfirmReturn: (requestId: number) => void;
  registrationStatus: VehicleRegistrationStatusResponse | null;
  registrationStatusLoading: boolean;
  registrationStatusError: string | null;
  resubmitOpen: boolean;
  onRetryRegistrationStatus: () => void;
  onOpenResubmit: () => void;
  onCancelResubmit: () => void;
  onResubmitSuccess: () => void;
  onCheckRegistrationStatus: () => Promise<VehicleRegistrationStatusResponse | null>;
  registrationValues: RegistrationValues;
  registrationInitialValues: RegistrationValues;
  registrationPhoto: RegistrationPhoto | null;
  onRegistrationValuesChange: (values: RegistrationValues) => void;
  onRegistrationPhotoChange: (photo: RegistrationPhoto | null) => void;
}

export default function MyOwnedVehicleSection({
  vehicle,
  pickupLocation,
  onPickupLocationChange,
  action,
  actionRequestId,
  refreshing,
  error,
  incomingRequests,
  incomingTotal,
  incomingLoadedCount,
  hasMoreIncoming,
  incomingLoading,
  incomingLoadedSuccessfully,
  incomingError,
  requestMessages,
  returnNote,
  onReturnNoteChange,
  onRequestMessageChange,
  onRefresh,
  onRetry,
  onRetryIncoming,
  onLoadMoreIncoming,
  onList,
  onUnlist,
  onApprove,
  onReject,
  onConfirmReturn,
  registrationStatus,
  registrationStatusLoading,
  registrationStatusError,
  resubmitOpen,
  onRetryRegistrationStatus,
  onOpenResubmit,
  onCancelResubmit,
  onResubmitSuccess,
  onCheckRegistrationStatus,
  registrationValues,
  registrationInitialValues,
  registrationPhoto,
  onRegistrationValuesChange,
  onRegistrationPhotoChange,
}: MyOwnedVehicleSectionProps) {
  const scrollRef = useRef<ScrollView | null>(null);
  const focusedInputTarget = useRef<number | null>(null);
  const [keyboardHeight, setKeyboardHeight] = useState(0);
  const trimmedPickupLocation = pickupLocation.trim();
  const isVerified = vehicle.verification_status === 'verified';
  const hasAssignment = vehicle.lent_out !== null;
  const requestsForVehicle = incomingRequests.filter((item) => item.vehicle_id === vehicle.vehicle_id);

  useEffect(() => {
    const showSubscription = Keyboard.addListener('keyboardDidShow', (event) => {
      setKeyboardHeight(event.endCoordinates.height);
      const target = focusedInputTarget.current;
      if (target !== null) {
        scrollRef.current?.getScrollResponder().scrollResponderScrollNativeHandleToKeyboard(target, 100, true);
      }
    });
    const hideSubscription = Keyboard.addListener('keyboardDidHide', () => {
      setKeyboardHeight(0);
      focusedInputTarget.current = null;
    });
    return () => {
      showSubscription.remove();
      hideSubscription.remove();
    };
  }, []);

  const handleInputFocus = (target: number) => {
    focusedInputTarget.current = target;
    if (keyboardHeight > 0) {
      scrollRef.current?.getScrollResponder().scrollResponderScrollNativeHandleToKeyboard(target, 100, true);
    }
  };

  return (
    <KeyboardAvoidingView
      style={styles.keyboardView}
      behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
    >
      <ScrollView
        ref={scrollRef}
        style={styles.scroll}
        contentContainerStyle={[styles.content, { paddingBottom: keyboardHeight + 24 }]}
        keyboardShouldPersistTaps="handled"
        keyboardDismissMode="on-drag"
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
          {registrationStatusError ? (
            <View style={styles.inlineNotice}>
              <Text style={styles.errorText}>{registrationStatusError}</Text>
              <Pressable accessibilityRole="button" onPress={onRetryRegistrationStatus}>
                <Text style={styles.retryText}>Retry vehicle status</Text>
              </Pressable>
            </View>
          ) : null}
          {vehicle.verification_status === 'pending' ? (
            <Text style={styles.mutedText}>Your vehicle registration is pending review.</Text>
          ) : null}
          {vehicle.verification_status === 'rejected' && !registrationStatusError && !registrationStatus ? (
            <View style={styles.registrationLoading}>
              {registrationStatusLoading ? <ActivityIndicator size="small" color="#2DD4BF" /> : null}
              <Text style={styles.mutedText}>Loading registration review…</Text>
            </View>
          ) : null}
          {vehicle.verification_status === 'rejected' && registrationStatus ? (
            <View style={styles.rejectionPanel}>
              <Text style={styles.statusTitle}>Vehicle registration rejected</Text>
              {registrationStatus.rejection_reason ? (
                <Text style={styles.errorText}>Reason: {registrationStatus.rejection_reason}</Text>
              ) : null}
              {resubmitOpen ? (
                <VehicleRegistrationForm
                  rejectedVehicle={registrationStatus}
                  values={registrationValues}
                  initialValues={registrationInitialValues}
                  photo={registrationPhoto}
                  onValuesChange={onRegistrationValuesChange}
                  onPhotoChange={onRegistrationPhotoChange}
                  onCancel={onCancelResubmit}
                  onSuccess={onResubmitSuccess}
                  onCheckStatus={onCheckRegistrationStatus}
                />
              ) : (
                <ActionButton label="Resubmit registration" onPress={onOpenResubmit} />
              )}
            </View>
          ) : null}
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
                <>
                  <Text style={styles.returnText}>The borrower has tapped Return.</Text>
                  {vehicle.lent_out.request_id !== null ? (
                    <>
                      <Text style={styles.inputLabel}>Condition note (optional)</Text>
                      <TextInput
                        accessibilityLabel="Condition note"
                        onFocus={(event) => handleInputFocus(event.nativeEvent.target)}
                        value={returnNote}
                        onChangeText={onReturnNoteChange}
                        placeholder="Add a note about the vehicle condition"
                        placeholderTextColor="#78AAA4"
                        maxLength={255}
                        editable={action === null}
                        style={styles.input}
                      />
                      <Text style={styles.mutedText}>Up to 255 characters; leave blank for no note.</Text>
                      <ActionButton
                        label="Confirm return"
                        loading={action === 'confirming-return' && actionRequestId === vehicle.lent_out.request_id}
                        disabled={action !== null}
                        onPress={() => onConfirmReturn(vehicle.lent_out!.request_id!)}
                      />
                    </>
                  ) : (
                    <Text style={styles.errorText}>Return request details are unavailable.</Text>
                  )}
                </>
              ) : (
                <Text style={styles.mutedText}>Waiting for the borrower to tap Return.</Text>
              )}
            </View>
          ) : !isVerified ? null : (
            <View style={styles.listingControls}>
              {vehicle.is_listed_for_borrow ? <Text style={styles.listedText}>Listed</Text> : null}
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

        {isVerified && !hasAssignment ? (
          <View style={styles.card}>
            <Text style={styles.sectionTitle}>Incoming requests</Text>
            {!incomingLoadedSuccessfully ? (
              <View style={styles.listState}>
                {incomingError ? (
                  <>
                    <Text style={styles.errorText}>{incomingError}</Text>
                    <ActionButton label="Retry requests" onPress={onRetryIncoming} />
                  </>
                ) : (
                  <>
                    <ActivityIndicator size="small" color="#2DD4BF" />
                    <Text style={styles.mutedText}>Loading incoming requests…</Text>
                  </>
                )}
              </View>
            ) : (
              <>
                {incomingError ? (
                  <View style={styles.inlineNotice}>
                    <Text style={styles.errorText}>{incomingError}</Text>
                    <Pressable accessibilityRole="button" onPress={onRetryIncoming}>
                      <Text style={styles.retryText}>Retry requests</Text>
                    </Pressable>
                  </View>
                ) : null}
                {requestsForVehicle.length === 0 ? (
                  <Text style={styles.mutedText}>No pending requests.</Text>
                ) : requestsForVehicle.map((request) => {
                  const message = requestMessages[request.request_id] ?? '';
                  const trimmedMessage = message.trim();
                  return (
                    <View key={request.request_id} style={styles.requestCard}>
                      {request.borrower ? (
                        <>
                          <Text style={styles.requestName}>
                            {request.borrower.first_name} {request.borrower.last_name}
                          </Text>
                          <Detail label="Contact number" value={request.borrower.contact_number} />
                          <Detail label="License" value={request.borrower.license_number_masked} />
                          <Detail
                            label="License expiry"
                            value={new Date(`${request.borrower.license_expiry_date}T00:00:00`).toLocaleDateString()}
                          />
                        </>
                      ) : (
                        <Text style={styles.mutedText}>Borrower details unavailable</Text>
                      )}
                      <Detail label="Requested" value={new Date(request.created_at).toLocaleString()} />
                      <ActionButton
                        label="Approve"
                        loading={action === 'approving' && actionRequestId === request.request_id}
                        disabled={action !== null}
                        onPress={() => onApprove(request.request_id)}
                      />
                      <Text style={styles.inputLabel}>Message to borrower (required to reject)</Text>
                      <TextInput
                        accessibilityLabel={`Rejection message for request ${request.request_id}`}
                        onFocus={(event) => handleInputFocus(event.nativeEvent.target)}
                        value={message}
                        onChangeText={(value) => onRequestMessageChange(request.request_id, value)}
                        placeholder="Enter a short message"
                        placeholderTextColor="#78AAA4"
                        maxLength={255}
                        editable={action === null}
                        style={styles.input}
                      />
                      <Text style={styles.mutedText}>{trimmedMessage.length}/255 characters</Text>
                      <ActionButton
                        label="Reject"
                        loading={action === 'rejecting' && actionRequestId === request.request_id}
                        disabled={action !== null || trimmedMessage.length === 0}
                        onPress={() => onReject(request.request_id)}
                        secondary
                      />
                    </View>
                  );
                })}
                {hasMoreIncoming ? (
                  <>
                    <Text style={styles.mutedText}>
                      Showing {incomingLoadedCount} of {incomingTotal} pending requests.
                    </Text>
                    <ActionButton
                      label="Load more requests"
                      loading={incomingLoading}
                      disabled={incomingLoading || action !== null}
                      onPress={onLoadMoreIncoming}
                      secondary
                    />
                  </>
                ) : null}
              </>
            )}
          </View>
        ) : null}
      </ScrollView>
    </KeyboardAvoidingView>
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
  keyboardView: { flex: 1 },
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
  sectionTitle: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 16 },
  requestName: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 14 },
  returnText: { color: '#F5D9A8', fontFamily: 'Poppins_500Medium', fontSize: 12 },
  listedText: { color: '#2DD4BF', fontFamily: 'Poppins_600SemiBold', fontSize: 13 },
  listingControls: { gap: 6, marginTop: 5 },
  requestCard: { borderWidth: 1, borderColor: '#25877D', borderRadius: 9, backgroundColor: '#042F2E', padding: 12, gap: 7 },
  listState: { alignItems: 'center', gap: 10, paddingVertical: 12 },
  inputLabel: { color: '#E2F2EF', fontFamily: 'Poppins_500Medium', fontSize: 12 },
  input: { minHeight: 44, borderWidth: 1, borderColor: '#25877D', borderRadius: 8, paddingHorizontal: 12, color: '#FFFFFF', backgroundColor: '#042F2E', fontFamily: 'Poppins_400Regular', fontSize: 13 },
  mutedText: { color: '#A9D1CC', fontFamily: 'Poppins_400Regular', fontSize: 11 },
  lentNotice: { borderRadius: 9, backgroundColor: '#0B4944', padding: 12, gap: 6, marginTop: 4 },
  inlineNotice: { borderRadius: 9, backgroundColor: '#123F3C', padding: 12, gap: 6 },
  registrationLoading: { alignItems: 'center', gap: 6 },
  rejectionPanel: { borderRadius: 9, backgroundColor: '#123F3C', padding: 12, gap: 8 },
  errorText: { color: '#F5D9A8', fontFamily: 'Poppins_400Regular', fontSize: 12 },
  retryText: { color: '#2DD4BF', fontFamily: 'Poppins_600SemiBold', fontSize: 12 },
  actionButton: { minHeight: 42, borderRadius: 8, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 14, paddingVertical: 10, marginTop: 5, backgroundColor: '#07877A' },
  secondaryButton: { backgroundColor: '#0C5C55', borderWidth: 1, borderColor: '#25877D' },
  disabledButton: { opacity: 0.5 },
  actionButtonText: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 13 },
});
