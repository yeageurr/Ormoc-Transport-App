import { Ionicons } from '@expo/vector-icons';
import { isAxiosError } from 'axios';
import { useFocusEffect } from 'expo-router';
import { useCallback, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  Pressable,
  RefreshControl,
  ScrollView,
  StatusBar,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import {
  cancelBorrowRequest,
  createBorrowRequest,
  getBorrowingErrorMessage,
  getMyOwnedVehicle,
  getMyBorrowRequests,
  getVehiclePool,
  listMyVehicleForBorrowing,
  requestBorrowReturn,
  unlistMyVehicleFromBorrowing,
  type BorrowRequestMineItem,
  type OwnedVehicleItem,
  type VehiclePoolItem,
} from '@/api/borrowingAPI';
import MyOwnedVehicleSection from '@/components/MyOwnedVehicleSection';
import MyVehicleSection from '@/components/MyVehicleSection';

const POOL_PAGE_SIZE = 20;
const REQUESTS_PAGE_SIZE = 200;

type VehicleSection = 'pool' | 'mine';

export default function VehiclesScreen() {
  const [section, setSection] = useState<VehicleSection>('pool');
  const [poolItems, setPoolItems] = useState<VehiclePoolItem[]>([]);
  const [poolTotal, setPoolTotal] = useState(0);
  const [poolPage, setPoolPage] = useState(1);
  const [poolLoading, setPoolLoading] = useState(false);
  const [poolRefreshing, setPoolRefreshing] = useState(false);
  const [poolError, setPoolError] = useState<string | null>(null);
  const [requests, setRequests] = useState<BorrowRequestMineItem[]>([]);
  const [requestsLoading, setRequestsLoading] = useState(false);
  const [requestsError, setRequestsError] = useState<string | null>(null);
  const [requestsLoadedSuccessfully, setRequestsLoadedSuccessfully] = useState(false);
  const [ownedVehicle, setOwnedVehicle] = useState<OwnedVehicleItem | null>(null);
  const [ownedVehicleLoadedSuccessfully, setOwnedVehicleLoadedSuccessfully] = useState(false);
  const [ownedVehicleLoading, setOwnedVehicleLoading] = useState(false);
  const [ownedVehicleError, setOwnedVehicleError] = useState<string | null>(null);
  const [pickupLocation, setPickupLocation] = useState('');
  const [ownerAction, setOwnerAction] = useState<'listing' | 'unlisting' | null>(null);
  const [requestingVehicleId, setRequestingVehicleId] = useState<number | null>(null);
  const [cancellingRequestId, setCancellingRequestId] = useState<number | null>(null);
  const [requestBusy, setRequestBusy] = useState(false);
  const [cancelBusy, setCancelBusy] = useState(false);
  const [returningRequestId, setReturningRequestId] = useState<number | null>(null);
  const poolSequence = useRef(0);
  const requestsSequence = useRef(0);
  const ownedVehicleSequence = useRef(0);
  const pickupDraftVehicleId = useRef<number | null>(null);
  const refreshSequence = useRef(0);
  const requestInFlight = useRef(false);
  const cancelInFlight = useRef(false);
  const returnInFlight = useRef(false);
  const ownerActionInFlight = useRef(false);

  const loadPool = useCallback(async (page: number, append: boolean) => {
    const sequence = ++poolSequence.current;
    setPoolError(null);
    setPoolLoading(true);
    try {
      const result = await getVehiclePool(page, POOL_PAGE_SIZE);
      if (sequence !== poolSequence.current) return;
      setPoolItems((current) => {
        if (!append) return result.items;
        const byId = new Map(current.map((item) => [item.vehicle_id, item]));
        for (const item of result.items) byId.set(item.vehicle_id, item);
        return [...byId.values()];
      });
      setPoolTotal(result.total);
      setPoolPage(result.page);
    } catch (error) {
      if (sequence === poolSequence.current) {
        setPoolError(getBorrowingErrorMessage(error, 'Could not load the vehicle pool. Check your connection and try again.'));
      }
    } finally {
      if (sequence === poolSequence.current) setPoolLoading(false);
    }
  }, []);

  const loadRequests = useCallback(async () => {
    const sequence = ++requestsSequence.current;
    setRequestsError(null);
    setRequestsLoading(true);
    try {
      const result = await getMyBorrowRequests(1, REQUESTS_PAGE_SIZE);
      if (sequence !== requestsSequence.current) return;
      setRequests(result.items);
      setRequestsLoadedSuccessfully(true);
    } catch (error) {
      if (sequence === requestsSequence.current) {
        setRequestsError(getBorrowingErrorMessage(error, 'Could not load your borrow request status.'));
      }
    } finally {
      if (sequence === requestsSequence.current) setRequestsLoading(false);
    }
  }, []);

  const loadOwnedVehicle = useCallback(async () => {
    const sequence = ++ownedVehicleSequence.current;
    setOwnedVehicleError(null);
    setOwnedVehicleLoading(true);
    try {
      const result = await getMyOwnedVehicle();
      if (sequence !== ownedVehicleSequence.current) return;
      setOwnedVehicle(result.vehicle);
      setOwnedVehicleLoadedSuccessfully(true);
      if (result.vehicle && pickupDraftVehicleId.current !== result.vehicle.vehicle_id) {
        pickupDraftVehicleId.current = result.vehicle.vehicle_id;
        setPickupLocation(result.vehicle.pickup_location ?? '');
      } else if (!result.vehicle) {
        pickupDraftVehicleId.current = null;
      }
    } catch (error) {
      if (sequence === ownedVehicleSequence.current) {
        setOwnedVehicleError(
          getBorrowingErrorMessage(error, 'Could not load your vehicle. Check your connection and try again.'),
        );
      }
    } finally {
      if (sequence === ownedVehicleSequence.current) setOwnedVehicleLoading(false);
    }
  }, []);

  const refresh = useCallback(async () => {
    const sequence = ++refreshSequence.current;
    setPoolRefreshing(true);
    await Promise.all([loadPool(1, false), loadRequests()]);
    if (sequence === refreshSequence.current) setPoolRefreshing(false);
  }, [loadPool, loadRequests]);

  const refreshMyVehicle = useCallback(async () => {
    await Promise.all([loadOwnedVehicle(), loadRequests()]);
  }, [loadOwnedVehicle, loadRequests]);

  useFocusEffect(useCallback(() => {
    void loadRequests();
    if (section === 'pool') void loadPool(1, false);
    if (section === 'mine') void loadOwnedVehicle();
    return () => {
      poolSequence.current += 1;
      requestsSequence.current += 1;
      ownedVehicleSequence.current += 1;
      refreshSequence.current += 1;
      setPoolRefreshing(false);
      setRequestsLoading(false);
      setOwnedVehicleLoading(false);
    };
  }, [loadOwnedVehicle, loadPool, loadRequests, section]));

  const pendingRequest = requests.find((item) => item.status === 'pending') ?? null;
  const latestRequest = requests[0] ?? null;
  const approvedRequest = !pendingRequest && latestRequest?.status === 'approved' ? latestRequest : null;
  const rejectedRequest = !pendingRequest && latestRequest?.status === 'rejected' ? latestRequest : null;
  const requestButtonsDisabled = Boolean(pendingRequest || approvedRequest);

  const refreshAfterAction = async () => {
    await Promise.all([loadPool(1, false), loadRequests()]);
  };

  const applyListingResponse = (result: {
    vehicle_id: number;
    is_listed_for_borrow: boolean;
    pickup_location: string | null;
  }) => {
    ownedVehicleSequence.current += 1;
    setOwnedVehicle((current) => current && current.vehicle_id === result.vehicle_id
      ? {
        ...current,
        is_listed_for_borrow: result.is_listed_for_borrow,
        pickup_location: result.pickup_location,
      }
      : current);
    pickupDraftVehicleId.current = result.vehicle_id;
    setPickupLocation(result.pickup_location ?? '');
  };

  const updateOwnerListing = async () => {
    if (ownerActionInFlight.current) return;
    const trimmedLocation = pickupLocation.trim();
    if (trimmedLocation.length < 1 || trimmedLocation.length > 120) return;
    ownerActionInFlight.current = true;
    setOwnerAction('listing');
    try {
      const result = await listMyVehicleForBorrowing(trimmedLocation);
      applyListingResponse(result);
      await loadOwnedVehicle();
      Alert.alert('Vehicle listed', 'Your pickup location was saved and the vehicle is listed for borrowing.');
    } catch (error) {
      const status = isAxiosError(error) ? error.response?.status : undefined;
      Alert.alert(
        'Vehicle listing',
        status === 422
          ? 'Please enter a pickup location from 1 to 120 characters.'
          : getBorrowingErrorMessage(error),
      );
      if (status === 404 || status === 409) await loadOwnedVehicle();
    } finally {
      ownerActionInFlight.current = false;
      setOwnerAction(null);
    }
  };

  const runUnlist = async (guardAlreadyHeld = false) => {
    if (!guardAlreadyHeld) {
      if (ownerActionInFlight.current) return;
      ownerActionInFlight.current = true;
    }
    setOwnerAction('unlisting');
    try {
      const result = await unlistMyVehicleFromBorrowing();
      applyListingResponse(result);
      await loadOwnedVehicle();
      Alert.alert('Vehicle unlisted', 'The vehicle is no longer listed. Pending requests were cancelled.');
    } catch (error) {
      const status = isAxiosError(error) ? error.response?.status : undefined;
      Alert.alert(
        'Vehicle listing',
        status === 422 ? 'Could not update the listing. Please try again.' : getBorrowingErrorMessage(error),
      );
      if (status === 404 || status === 409) await loadOwnedVehicle();
    } finally {
      ownerActionInFlight.current = false;
      setOwnerAction(null);
    }
  };

  const confirmUnlist = () => {
    if (ownerActionInFlight.current) return;
    ownerActionInFlight.current = true;
    try {
      Alert.alert(
        'Unlist vehicle?',
        'Any pending requests for this vehicle will be cancelled.',
        [
          { text: 'Keep listed', style: 'cancel', onPress: () => { ownerActionInFlight.current = false; } },
          { text: 'Unlist', style: 'destructive', onPress: () => { void runUnlist(true); } },
        ],
        { cancelable: false },
      );
    } catch {
      ownerActionInFlight.current = false;
    }
  };

  const runBorrowRequest = async (vehicleId: number) => {
    if (requestInFlight.current || requestButtonsDisabled) return;
    requestInFlight.current = true;
    setRequestBusy(true);
    setRequestingVehicleId(vehicleId);
    try {
      await createBorrowRequest(vehicleId);
      await refreshAfterAction();
      Alert.alert('Request sent', 'Your borrow request was sent to the vehicle owner.');
    } catch (error) {
      const status = isAxiosError(error) ? error.response?.status : undefined;
      Alert.alert(
        'Borrow request',
        status === 422 ? 'Please check the request and try again.' : getBorrowingErrorMessage(error),
      );
      if (status === 404 || status === 409) await refreshAfterAction();
    } finally {
      requestInFlight.current = false;
      setRequestBusy(false);
      setRequestingVehicleId(null);
    }
  };

  const confirmBorrowRequest = (vehicle: VehiclePoolItem) => {
    Alert.alert(
      'Request to borrow?',
      'A driver can have only one pending borrow request at a time.',
      [
        { text: 'Cancel', style: 'cancel' },
        { text: 'Send request', onPress: () => { void runBorrowRequest(vehicle.vehicle_id); } },
      ],
    );
  };

  const runCancelRequest = async (requestId: number) => {
    if (cancelInFlight.current) return;
    cancelInFlight.current = true;
    setCancelBusy(true);
    setCancellingRequestId(requestId);
    try {
      await cancelBorrowRequest(requestId);
      await refreshAfterAction();
      Alert.alert('Request cancelled', 'Your pending borrow request was cancelled.');
    } catch (error) {
      const status = isAxiosError(error) ? error.response?.status : undefined;
      Alert.alert(
        'Cancel request',
        status === 422 ? 'Please check the request and try again.' : getBorrowingErrorMessage(error),
      );
      if (status === 404 || status === 409) await refreshAfterAction();
    } finally {
      cancelInFlight.current = false;
      setCancelBusy(false);
      setCancellingRequestId(null);
    }
  };

  const runReturnRequest = async (requestId: number) => {
    setReturningRequestId(requestId);
    try {
      const result = await requestBorrowReturn(requestId);
      setRequests((current) => current.map((item) => (
        item.request_id === result.request_id
          ? { ...item, return_requested_at: result.return_requested_at }
          : item
      )));
      // Starting this load increments the sequence immediately, superseding any older request load.
      await loadRequests();
      Alert.alert('Return requested', 'Waiting for the owner to confirm the return.');
    } catch (error) {
      const status = isAxiosError(error) ? error.response?.status : undefined;
      Alert.alert(
        'Return request',
        status === 422
          ? 'Please check the request and try again.'
          : getBorrowingErrorMessage(error),
      );
      if (status === 404 || status === 409) await loadRequests();
    } finally {
      returnInFlight.current = false;
      setReturningRequestId(null);
    }
  };

  const confirmReturnRequest = (request: BorrowRequestMineItem) => {
    if (returnInFlight.current) return;
    returnInFlight.current = true;
    try {
      Alert.alert(
        'Mark vehicle as returned?',
        'Only do this after you have given the vehicle back to its owner. This cannot be undone.',
        [
          {
            text: 'Not yet',
            style: 'cancel',
            onPress: () => { returnInFlight.current = false; },
          },
          {
            text: 'Yes, I returned it',
            onPress: () => { void runReturnRequest(request.request_id); },
          },
        ],
        { cancelable: false },
      );
    } catch {
      returnInFlight.current = false;
    }
  };

  const confirmCancelRequest = (request: BorrowRequestMineItem) => {
    Alert.alert(
      'Cancel borrow request?',
      `Cancel your request for ${request.vehicle.plate_number}?`,
      [
        { text: 'Keep request', style: 'cancel' },
        { text: 'Cancel request', style: 'destructive', onPress: () => { void runCancelRequest(request.request_id); } },
      ],
    );
  };

  const loadMore = () => {
    if (!poolLoading && poolItems.length < poolTotal) void loadPool(poolPage + 1, true);
  };

  return (
    <SafeAreaView style={styles.screen} edges={['top']}>
      <StatusBar barStyle="light-content" />
      <Text style={styles.title}>Vehicles</Text>
      <View style={styles.sectionTabs}>
        <SectionButton label="Vehicle Pool" active={section === 'pool'} onPress={() => setSection('pool')} />
        <SectionButton label="My Vehicle" active={section === 'mine'} onPress={() => setSection('mine')} />
      </View>

      {section === 'mine' ? (
        !ownedVehicleLoadedSuccessfully ? (
          <View style={styles.centerState}>
            {ownedVehicleError ? (
              <>
                <Text style={styles.bodyText}>{ownedVehicleError}</Text>
                <ActionButton label="Retry vehicle status" onPress={() => void loadOwnedVehicle()} />
              </>
            ) : (
              <>
                <ActivityIndicator size="large" color="#2DD4BF" />
                <Text style={styles.mutedText}>Loading vehicle status…</Text>
              </>
            )}
          </View>
        ) : ownedVehicle ? (
          <MyOwnedVehicleSection
            key={ownedVehicle.vehicle_id}
            vehicle={ownedVehicle}
            pickupLocation={pickupLocation}
            onPickupLocationChange={setPickupLocation}
            action={ownerAction}
            refreshing={ownedVehicleLoading || requestsLoading}
            error={ownedVehicleError}
            onRefresh={() => void refreshMyVehicle()}
            onRetry={() => void loadOwnedVehicle()}
            onList={() => void updateOwnerListing()}
            onUnlist={confirmUnlist}
          />
        ) : (
          <>
            {ownedVehicleError ? (
              <View style={styles.inlineNotice}>
                <Text style={styles.noticeText}>{ownedVehicleError}</Text>
                <Pressable accessibilityRole="button" onPress={() => void loadOwnedVehicle()}>
                  <Text style={styles.retryText}>Retry vehicle status</Text>
                </Pressable>
              </View>
            ) : null}
            <MyVehicleSection
              requests={requests}
              loadedSuccessfully={requestsLoadedSuccessfully}
              loading={ownedVehicleLoading || requestsLoading}
              error={requestsError}
              returningRequestId={returningRequestId}
              onRetry={() => void loadRequests()}
              onRefresh={() => void refreshMyVehicle()}
              onReturn={confirmReturnRequest}
              onOpenPool={() => setSection('pool')}
            />
          </>
        )
      ) : (
        <ScrollView
          style={styles.scroll}
          contentContainerStyle={styles.poolContent}
          refreshControl={<RefreshControl refreshing={poolRefreshing} onRefresh={() => void refresh()} tintColor="#2DD4BF" />}
        >
          {requestsLoading && requests.length === 0 && !requestsError ? (
            <View style={styles.requestStatusLoading}>
              <ActivityIndicator size="small" color="#2DD4BF" />
              <Text style={styles.mutedText}>Checking your request status…</Text>
            </View>
          ) : null}
          {requestsError ? (
            <View style={styles.inlineNotice}>
              <Text style={styles.noticeText}>{requestsError}</Text>
              <Pressable accessibilityRole="button" onPress={() => void loadRequests()}>
                <Text style={styles.retryText}>Retry request status</Text>
              </Pressable>
            </View>
          ) : null}
          {pendingRequest ? (
            <View style={styles.statusCard}>
              <Text style={styles.statusTitle}>Waiting for the owner</Text>
              <Text style={styles.bodyText}>{pendingRequest.vehicle.plate_number}</Text>
              {pendingRequest.vehicle.pickup_location ? <Text style={styles.mutedText}>{pendingRequest.vehicle.pickup_location}</Text> : null}
              <Text style={styles.mutedText}>You already have a pending request.</Text>
              <ActionButton
                label="Cancel request"
                loading={cancellingRequestId === pendingRequest.request_id}
                disabled={cancelBusy}
                onPress={() => confirmCancelRequest(pendingRequest)}
                secondary
              />
            </View>
          ) : null}
          {rejectedRequest ? (
            <View style={styles.statusCard}>
              <Text style={styles.statusTitle}>Request declined</Text>
              {rejectedRequest.owner_message ? <Text style={styles.bodyText}>{rejectedRequest.owner_message}</Text> : null}
              <Text style={styles.mutedText}>Decided {new Date(rejectedRequest.decided_at ?? rejectedRequest.created_at).toLocaleDateString()}</Text>
            </View>
          ) : null}
          {approvedRequest ? (
            <View style={styles.statusCard}>
              <Text style={styles.statusTitle}>Your request was approved.</Text>
              <ActionButton label="View my vehicle" onPress={() => setSection('mine')} secondary />
            </View>
          ) : null}

          {poolError && poolItems.length === 0 ? (
            <View style={styles.centerState}>
              <Text style={styles.bodyText}>{poolError}</Text>
              <ActionButton label="Retry" onPress={() => void refresh()} />
            </View>
          ) : poolLoading && poolItems.length === 0 ? (
            <View style={styles.centerState}><ActivityIndicator size="large" color="#2DD4BF" /><Text style={styles.mutedText}>Loading vehicles…</Text></View>
          ) : poolItems.length === 0 ? (
            <View style={styles.centerState}>
              <Ionicons name="car-outline" size={38} color="#78AAA4" />
              <Text style={styles.statusTitle}>No vehicles available</Text>
              {poolError ? (
                <View style={styles.inlineNotice}>
                  <Text style={styles.noticeText}>{poolError}</Text>
                  <Pressable accessibilityRole="button" onPress={() => void refresh()}>
                    <Text style={styles.retryText}>Retry vehicle list</Text>
                  </Pressable>
                </View>
              ) : null}
            </View>
          ) : (
            <>
              {poolError ? <Text style={styles.noticeText}>{poolError}</Text> : null}
              {poolItems.map((vehicle) => (
                <View key={vehicle.vehicle_id} style={styles.vehicleCard}>
                  <View style={styles.vehicleHeader}>
                    <Text style={styles.plate}>{vehicle.plate_number}</Text>
                    <View style={[styles.colorSwatch, { backgroundColor: vehicle.body_color }]} />
                  </View>
                  <Detail label="Body number" value={vehicle.body_number} />
                  <Detail label="Type" value={vehicle.vehicle_type} />
                  <Detail label="Condition" value={vehicle.condition} />
                  <Detail label="Pickup" value={vehicle.pickup_location ?? 'Not specified'} />
                  <Detail label="Route" value={vehicle.last_trip_route ? `${vehicle.last_trip_route.origin_name} to ${vehicle.last_trip_route.destination_name}` : 'Route not available yet'} />
                  <Detail label="Owner" value={vehicle.owner_name} />
                  {requestButtonsDisabled ? <Text style={styles.mutedText}>{pendingRequest ? 'Cancel your pending request before requesting another vehicle.' : 'You already have an approved request.'}</Text> : null}
                  <ActionButton
                    label="Request borrow"
                    loading={requestingVehicleId === vehicle.vehicle_id}
                    disabled={requestButtonsDisabled || requestBusy}
                    onPress={() => confirmBorrowRequest(vehicle)}
                  />
                </View>
              ))}
              {poolItems.length < poolTotal && poolPage * POOL_PAGE_SIZE < poolTotal ? (
                <ActionButton label="Load more" loading={poolLoading} disabled={poolLoading} onPress={loadMore} secondary />
              ) : null}
            </>
          )}
        </ScrollView>
      )}
    </SafeAreaView>
  );
}

function SectionButton({ label, active, onPress }: { label: string; active: boolean; onPress: () => void }) {
  return (
    <Pressable accessibilityRole="tab" accessibilityState={{ selected: active }} onPress={onPress} style={[styles.sectionButton, active && styles.sectionButtonActive]}>
      <Text style={[styles.sectionButtonText, active && styles.sectionButtonTextActive]}>{label}</Text>
    </Pressable>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return <Text style={styles.detailText}><Text style={styles.detailLabel}>{label}: </Text>{value}</Text>;
}

function ActionButton({ label, onPress, loading = false, disabled = false, secondary = false }: {
  label: string;
  onPress: () => void;
  loading?: boolean;
  disabled?: boolean;
  secondary?: boolean;
}) {
  return (
    <Pressable accessibilityRole="button" disabled={disabled || loading} onPress={onPress} style={[styles.actionButton, secondary && styles.secondaryButton, (disabled || loading) && styles.disabledButton]}>
      {loading ? <ActivityIndicator size="small" color={secondary ? '#D7F5F0' : '#FFFFFF'} /> : <Text style={styles.actionButtonText}>{label}</Text>}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#042F2E', paddingHorizontal: 18, paddingTop: 12 },
  title: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 24, marginBottom: 14 },
  sectionTabs: { flexDirection: 'row', backgroundColor: '#0B4944', borderRadius: 10, padding: 4, marginBottom: 12 },
  sectionButton: { flex: 1, alignItems: 'center', paddingVertical: 10, borderRadius: 8 },
  sectionButtonActive: { backgroundColor: '#0D766B' },
  sectionButtonText: { color: '#A9D1CC', fontFamily: 'Poppins_500Medium', fontSize: 13 },
  sectionButtonTextActive: { color: '#FFFFFF' },
  scroll: { flex: 1 },
  poolContent: { gap: 12, paddingBottom: 24 },
  statusCard: { borderWidth: 1, borderColor: '#187B70', borderRadius: 12, backgroundColor: '#06443F', padding: 14, gap: 7 },
  statusTitle: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 15 },
  bodyText: { color: '#E2F2EF', fontFamily: 'Poppins_400Regular', fontSize: 13 },
  mutedText: { color: '#A9D1CC', fontFamily: 'Poppins_400Regular', fontSize: 12 },
  inlineNotice: { borderRadius: 9, backgroundColor: '#123F3C', padding: 12, gap: 6 },
  requestStatusLoading: { flexDirection: 'row', alignItems: 'center', gap: 8, paddingVertical: 4 },
  noticeText: { color: '#F5D9A8', fontFamily: 'Poppins_400Regular', fontSize: 12 },
  retryText: { color: '#2DD4BF', fontFamily: 'Poppins_600SemiBold', fontSize: 12 },
  centerState: { alignItems: 'center', justifyContent: 'center', gap: 12, paddingVertical: 48 },
  vehicleCard: { borderWidth: 1, borderColor: '#155E58', borderRadius: 12, backgroundColor: '#063B37', padding: 14, gap: 7 },
  vehicleHeader: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: 3 },
  plate: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 17 },
  colorSwatch: { width: 22, height: 22, borderRadius: 6, borderWidth: 1, borderColor: '#A9D1CC' },
  detailText: { color: '#E2F2EF', fontFamily: 'Poppins_400Regular', fontSize: 12 },
  detailLabel: { color: '#85B8B1', fontFamily: 'Poppins_500Medium' },
  actionButton: { minHeight: 42, borderRadius: 8, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 14, paddingVertical: 10, marginTop: 5, backgroundColor: '#07877A' },
  secondaryButton: { backgroundColor: '#0C5C55', borderWidth: 1, borderColor: '#25877D' },
  disabledButton: { opacity: 0.5 },
  actionButtonText: { color: '#FFFFFF', fontFamily: 'Poppins_600SemiBold', fontSize: 13 },
});
