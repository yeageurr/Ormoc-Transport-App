import DateTimePicker, { DateTimePickerAndroid } from '@react-native-community/datetimepicker';
import { useState } from 'react';
import { Modal, Platform, Pressable, StyleSheet, Text, View } from 'react-native';

import { getPhilippineToday, isRealDate } from '@/utils/driverFieldValidation';
import { dateStringFromLocalDate, localNoonFromDateString, safeLicenseExpiryPickerDate } from '@/utils/licenseExpiryDate';

interface LicenseExpiryPickerProps {
  value: string;
  onChange: (value: string) => void;
  error?: string;
}

export default function LicenseExpiryPicker({ value, onChange, error }: LicenseExpiryPickerProps) {
  const [visible, setVisible] = useState(false);
  const [draft, setDraft] = useState(() => safeLicenseExpiryPickerDate(value, getPhilippineToday()));
  const today = getPhilippineToday();
  const minimumDate = localNoonFromDateString(today);
  const isExpired = isRealDate(value) && value < today;

  const openPicker = () => {
    const pickerDate = safeLicenseExpiryPickerDate(value, getPhilippineToday());
    if (Platform.OS === 'android') {
      DateTimePickerAndroid.open({
        value: pickerDate,
        minimumDate: localNoonFromDateString(getPhilippineToday()),
        mode: 'date',
        onChange: (event, selectedDate) => {
          if (event.type !== 'set' || !selectedDate) return;
          const selected = dateStringFromLocalDate(selectedDate);
          if (isRealDate(selected) && selected >= getPhilippineToday()) onChange(selected);
        },
      });
      return;
    }
    setDraft(pickerDate);
    setVisible(true);
  };

  const confirm = () => {
    const selected = dateStringFromLocalDate(draft);
    if (isRealDate(selected) && selected >= getPhilippineToday()) onChange(selected);
    setVisible(false);
  };

  return (
    <View style={styles.container}>
      <Text style={styles.label}>License expiry</Text>
      <Pressable accessibilityRole="button" onPress={openPicker} style={[styles.input, error ? styles.inputError : null]}>
        <Text style={value ? styles.value : styles.placeholder}>{value || 'Choose expiry date'}</Text>
      </Pressable>
      {isExpired ? <Text style={styles.error}>This license expiry date has passed. Pick a new date to continue.</Text> : null}
      {error && !isExpired ? <Text style={styles.error}>{error}</Text> : null}
      {Platform.OS === 'ios' ? (
        <Modal visible={visible} transparent animationType="fade" onRequestClose={() => setVisible(false)}>
          <View style={styles.backdrop}>
            <View style={styles.modalCard}>
              <View style={styles.modalActions}>
                <Pressable accessibilityRole="button" onPress={() => setVisible(false)} hitSlop={10}>
                  <Text style={styles.cancel}>Cancel</Text>
                </Pressable>
                <Pressable accessibilityRole="button" onPress={confirm} hitSlop={10}>
                  <Text style={styles.done}>Done</Text>
                </Pressable>
              </View>
              <DateTimePicker
                value={draft}
                mode="date"
                display="spinner"
                minimumDate={minimumDate}
                onChange={(event, selectedDate) => {
                  if (event.type === 'set' && selectedDate) setDraft(selectedDate);
                }}
              />
            </View>
          </View>
        </Modal>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { marginTop: 12 },
  label: { marginBottom: 6, color: '#111111', fontFamily: 'Poppins_500Medium', fontSize: 12 },
  input: { minHeight: 44, justifyContent: 'center', paddingHorizontal: 12, borderWidth: 1, borderColor: '#A9ADB0', borderRadius: 7, backgroundColor: '#FFFFFF' },
  inputError: { borderColor: '#F04444' },
  value: { color: '#111111', fontFamily: 'Poppins_400Regular', fontSize: 13 },
  placeholder: { color: '#73777A', fontFamily: 'Poppins_400Regular', fontSize: 13 },
  error: { marginTop: 5, color: '#B42318', fontFamily: 'Poppins_400Regular', fontSize: 11 },
  backdrop: { flex: 1, justifyContent: 'flex-end', backgroundColor: '#00000066' },
  modalCard: { paddingHorizontal: 18, paddingBottom: 24, borderTopLeftRadius: 14, borderTopRightRadius: 14, backgroundColor: '#FFFFFF' },
  modalActions: { flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 14 },
  cancel: { color: '#444444', fontFamily: 'Poppins_500Medium', fontSize: 14 },
  done: { color: '#007F86', fontFamily: 'Poppins_600SemiBold', fontSize: 14 },
});
